"""憲章原則 II、SC-004：金鑰內容與金鑰檔路徑不得出現在 log 或 HTTP 回應中。

使用真實的 GoogleSheetsGateway（未注入假 gateway），但金鑰檔是內容無效的假檔案，因此會在載入憑證時
失敗並回 `GOOGLE_NOT_CONFIGURED`，不會連線到 Google。
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pytest
import requests
from conftest import SHEET_URL, TEST_PASSCODE, FakeClock
from fastapi.testclient import TestClient

from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.models import Activity
from quiz_app.infra.settings import Settings
from quiz_app.main import create_app

MARKER = "FAKE-PRIVATE-KEY-MARKER"


def test_invalid_key_file_content_and_path_never_leak(
    tmp_path: Path,
    clock: FakeClock,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    key_file = tmp_path / "secret-folder" / "quiz-app-key.json"
    key_file.parent.mkdir()
    key_file.write_text(
        '{"type": "service_account", '
        '"client_email": "x@example-project.iam.gserviceaccount.com", '
        '"private_key": "-----BEGIN PRIVATE KEY-----' + MARKER + '-----END PRIVATE KEY-----"}',
        encoding="utf-8",
    )

    def no_network(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("不得連線到外部服務")

    monkeypatch.setattr(requests.Session, "request", no_network)
    settings = Settings(  # type: ignore[call-arg]
        _env_file=None, teacher_passcode=TEST_PASSCODE, google_service_account_file=key_file
    )
    with caplog.at_level(logging.DEBUG):
        app = create_app(settings, clock)
        container = app.state.container
        container.activity_repository.save_activity(
            Activity("act", "123456", ActivityStatus.PREPARING, 1, clock.now(), [])
        )
        token = container.session_store.create(Role.TEACHER).token
        with TestClient(app) as client:
            response = client.post(
                "/api/teacher/questions/import",
                json={"sheet_url": SHEET_URL},
                headers={"Authorization": f"Bearer {token}"},
            )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "GOOGLE_NOT_CONFIGURED"
    for leaked in (MARKER, str(key_file), key_file.name, "secret-folder"):
        assert leaked not in response.text
        assert leaked not in caplog.text
