"""RealtimeGateway 整合測試（FR-019；contracts/websocket.md）。"""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect


def test_valid_token_receives_auth_ok(client: TestClient, teacher_token: str) -> None:
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "payload": {"token": teacher_token}})
        assert ws.receive_json() == {"type": "auth.ok", "payload": {"role": "TEACHER"}}


def test_invalid_token_closes_with_4401(client: TestClient) -> None:
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "payload": {"token": "nope"}})
        with pytest.raises(WebSocketDisconnect) as excinfo:
            ws.receive_json()
    assert excinfo.value.code == 4401


def test_missing_auth_times_out_with_4401(client: TestClient) -> None:
    with client.websocket_connect("/ws") as ws:
        with pytest.raises(WebSocketDisconnect) as excinfo:
            ws.receive_json()
    assert excinfo.value.code == 4401


def test_non_envelope_message_closes_with_4400(client: TestClient) -> None:
    with client.websocket_connect("/ws") as ws:
        ws.send_text("this is not json")
        with pytest.raises(WebSocketDisconnect) as excinfo:
            ws.receive_json()
    assert excinfo.value.code == 4400


def test_malformed_message_after_auth_closes_with_4400(
    client: TestClient, student_token: str
) -> None:
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "payload": {"token": student_token}})
        ws.receive_json()
        ws.send_json(["not", "an", "envelope"])
        with pytest.raises(WebSocketDisconnect) as excinfo:
            ws.receive_json()
    assert excinfo.value.code == 4400


def test_snapshot_providers_run_in_order_after_auth_ok(
    client: TestClient, container: Any, student_token: str
) -> None:
    from quiz_app.realtime.events import EventType, ServerEvent

    container.gateway.add_snapshot_provider(
        lambda session: [ServerEvent(type=EventType.ROSTER_UPDATED, payload={"n": 1})]
    )
    container.gateway.add_snapshot_provider(
        lambda session: [ServerEvent(type=EventType.ROSTER_UPDATED, payload={"n": 2})]
    )
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "payload": {"token": student_token}})
        assert ws.receive_json()["type"] == "auth.ok"
        assert ws.receive_json() == {"type": "roster.updated", "payload": {"n": 1}}
        assert ws.receive_json() == {"type": "roster.updated", "payload": {"n": 2}}


def test_unknown_message_type_returns_error_and_keeps_connection(
    client: TestClient, student_token: str
) -> None:
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "payload": {"token": student_token}})
        ws.receive_json()
        ws.send_json({"type": "buzz.submit", "payload": {}})
        assert ws.receive_json()["payload"]["code"] == "UNKNOWN_MESSAGE"
        ws.send_json({"type": "buzz.submit", "payload": {}})
        assert ws.receive_json()["payload"]["code"] == "UNKNOWN_MESSAGE"
