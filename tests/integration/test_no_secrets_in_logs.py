"""log 不含機敏資料（憲章原則 II；FR-002）。

擷取老師進入（含錯誤通行碼）、學生加入、WebSocket auth 與未預期錯誤的 log，
確認通行碼與任何 token 都不會被寫入。
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

TEST_PASSCODE = "test-pass"
WRONG_PASSCODE = "wrong-secret-9137"
FORGED_TOKEN = "forged-token-5521"

Header = Callable[[str], dict[str, str]]


def _session(client: TestClient, role: str, body: dict[str, str] | None = None) -> str:
    response = client.post(f"/api/sessions/{role}", json=body or {})
    assert response.status_code == 201
    return str(response.json()["token"])


def test_passcode_and_tokens_never_logged(
    app: FastAPI,
    client: TestClient,
    container: Any,
    auth_header: Header,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    caplog.set_level(logging.DEBUG)

    # 老師進入：錯誤通行碼（回應也不得回顯輸入的通行碼）與正確通行碼。
    wrong = client.post("/api/sessions/teacher", json={"passcode": WRONG_PASSCODE})
    assert wrong.status_code == 401
    assert WRONG_PASSCODE not in wrong.text
    teacher = _session(client, "teacher", {"passcode": TEST_PASSCODE})

    # 老師建立活動，學生加入。
    created = client.post(
        "/api/teacher/activities", json={"group_names": ["甲", "乙"]}, headers=auth_header(teacher)
    )
    assert created.status_code == 201
    join_code = created.json()["activity"]["join_code"]
    student = _session(client, "student")
    joined = client.post(
        "/api/join",
        json={"join_code": join_code, "group_name": "甲", "nickname": "小明"},
        headers=auth_header(student),
    )
    assert joined.status_code == 200

    # WebSocket：有效 token 的 auth 與 heartbeat，以及偽造 token 的 auth（4401）。
    with client.websocket_connect("/ws") as socket:
        socket.send_json({"type": "auth", "payload": {"token": student}})
        assert socket.receive_json()["type"] == "auth.ok"
        socket.send_json({"type": "heartbeat", "payload": {}})
    with client.websocket_connect("/ws") as socket:
        socket.send_json({"type": "auth", "payload": {"token": FORGED_TOKEN}})
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_json()
        assert closed.value.code == 4401

    # 未預期錯誤：錯誤處理器會寫 log，請求帶著 Bearer token。
    def _explode(*args: object, **kwargs: object) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(container.membership_service, "join_group", _explode)
    failing_client = TestClient(app, raise_server_exceptions=False)
    failed = failing_client.post(
        "/api/join",
        json={"join_code": join_code, "group_name": "甲", "nickname": "小明"},
        headers=auth_header(student),
    )
    assert failed.status_code == 500
    assert failed.json()["error"]["code"] == "INTERNAL_ERROR"

    log_text = caplog.text
    # 確認真的擷取到應用程式的 log，避免空 log 讓測試失去意義。
    assert "未預期的錯誤：POST /api/join" in log_text
    for secret in (TEST_PASSCODE, WRONG_PASSCODE, teacher, student, FORGED_TOKEN):
        assert secret not in log_text
        for record in caplog.records:
            assert secret not in str(record.args)


def test_settings_repr_hides_passcode(settings: Any) -> None:
    assert TEST_PASSCODE not in repr(settings)
    assert TEST_PASSCODE not in str(settings)
