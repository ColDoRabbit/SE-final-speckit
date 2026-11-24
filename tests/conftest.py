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
    return Settings(_env_file=None, teacher_passcode=TEST_PASSCODE)  # type: ignore[call-arg]


@pytest.fixture
def app(settings: Any, clock: FakeClock) -> FastAPI:
    from quiz_app.main import create_app

    application = create_app(settings, clock)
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
