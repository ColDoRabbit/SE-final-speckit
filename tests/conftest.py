"""共用測試夾具（憲章原則 III；research R-09）。

`create_app` 在夾具執行時才匯入，讓測試可在實作完成前先寫好並確認失敗。
"""

from __future__ import annotations

import uuid
from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

import pytest

if TYPE_CHECKING:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

TEST_PASSCODE = "test-pass"
# 假的 Google 試算表網址（id 為 44 字元的假值，不對應任何真實試算表）。
SHEET_ID = "1FakeSpreadsheetId0123456789abcdefghijklmnop"
SHEET_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit"
WS_AUTH_TIMEOUT_SECONDS = 0.2
SWEEP_INTERVAL_SECONDS = 0.05


class FakeClock:
    """可手動推進的假時鐘，用來測試 30 秒逾時等時間邊界。"""

    def __init__(self) -> None:
        self._now = datetime(2026, 11, 24, 8, 0, 0, tzinfo=UTC)
        self._monotonic = 1000.0

    def now(self) -> datetime:
        return self._now

    def monotonic(self) -> float:
        return self._monotonic

    def advance(self, seconds: float) -> None:
        self._now += timedelta(seconds=seconds)
        self._monotonic += seconds


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def settings() -> Any:
    from quiz_app.infra.settings import Settings

    # _env_file=None：不讀取開發者本機的 .env，測試只用假通行碼。
    # google_service_account_file=None：明確停用，避免讀到系統環境變數中的真實金鑰（002 T015）。
    return Settings(  # type: ignore[call-arg]
        _env_file=None, teacher_passcode=TEST_PASSCODE, google_service_account_file=None
    )


@pytest.fixture
def fake_gateway() -> Any:
    """預設為一個工作表、6 題單題的學習單（002 research R-14）。"""
    from support.fake_guided_notes_gateway import FakeGuidedNotesGateway
    from support.guided_notes_builder import build_guided_notes, single

    sheet = build_guided_notes([single(number) for number in range(1, 7)])
    return FakeGuidedNotesGateway.with_grid(sheet.grid)


@pytest.fixture
def app(settings: Any, clock: FakeClock, fake_gateway: Any) -> FastAPI:
    from quiz_app.main import create_app

    application = create_app(settings, clock, fake_gateway)
    application.state.container.gateway.auth_timeout_seconds = WS_AUTH_TIMEOUT_SECONDS
    # 背景逾時檢查改為每 0.05 秒一次，讓 AC-026 測試不必真的等一秒。
    application.state.container.sweeper.INTERVAL_SECONDS = SWEEP_INTERVAL_SECONDS
    return application


@pytest.fixture
def container(app: FastAPI) -> Any:
    return app.state.container


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    from fastapi.testclient import TestClient

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_token(container: Any) -> Callable[[str], str]:
    """直接透過 SessionStore 建立 token，讓各 user story 可獨立測試。"""
    from quiz_app.domain.enums import Role

    def _make(role: str) -> str:
        return str(container.session_store.create(Role(role)).token)

    return _make


@pytest.fixture
def teacher_token(make_token: Callable[[str], str]) -> str:
    return make_token("TEACHER")


@pytest.fixture
def student_token(make_token: Callable[[str], str]) -> str:
    return make_token("STUDENT")


@pytest.fixture
def auth_header() -> Callable[[str], dict[str, str]]:
    def _header(token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

    return _header


@pytest.fixture
def seed_activity(container: Any, clock: FakeClock) -> Callable[..., Any]:
    """直接寫入 ActivityRepository 建立活動（含指定狀態），不經過 US1 的 API。"""
    from quiz_app.domain.enums import ActivityStatus
    from quiz_app.domain.models import Activity, Group

    counter = {"n": 0}

    def _seed(group_names: list[str], status: str = "PREPARING") -> Any:
        counter["n"] += 1
        activity = Activity(
            activity_id=str(uuid.uuid4()),
            join_code=f"{100000 + counter['n']:06d}",
            status=ActivityStatus(status),
            version=1,
            created_at=clock.now(),
            groups=[Group(group_id=str(uuid.uuid4()), name=name) for name in group_names],
        )
        container.activity_repository.save_activity(activity)
        return activity

    return _seed


@pytest.fixture
def import_questions(
    client: TestClient, auth_header: Callable[[str], dict[str, str]]
) -> Callable[..., Any]:
    """以老師 token 呼叫匯入 API，回傳 httpx 回應（002 contracts）。"""

    def _import(token: str, url: str = SHEET_URL) -> Any:
        return client.post(
            "/api/teacher/questions/import", json={"sheet_url": url}, headers=auth_header(token)
        )

    return _import
