"""US2 即時通訊整合測試（FR-012、FR-022；AC-030）。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient

Header = Callable[[str], dict[str, str]]
GROUPS = ["第一組", "第二組"]


def _join(client: TestClient, header: dict[str, str], code: str) -> None:
    response = client.post(
        "/api/join",
        json={"join_code": code, "group_name": "第一組", "nickname": "小明"},
        headers=header,
    )
    assert response.status_code == 200


def test_joined_student_gets_initial_state_snapshot(
    client: TestClient, auth_header: Header, student_token: str, seed_activity: Callable[..., Any]
) -> None:
    activity = seed_activity(GROUPS)
    _join(client, auth_header(student_token), activity.join_code)
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "payload": {"token": student_token}})
        assert ws.receive_json()["type"] == "auth.ok"
        assert ws.receive_json() == {
            "type": "activity.state_changed",
            "payload": activity.to_state_payload(),
        }


def test_ac_030_student_receives_activity_ended(
    client: TestClient,
    auth_header: Header,
    student_token: str,
    teacher_token: str,
    container: Any,
) -> None:
    created = client.post(
        "/api/teacher/activities",
        json={"group_names": GROUPS},
        headers=auth_header(teacher_token),
    ).json()["activity"]
    _join(client, auth_header(student_token), created["join_code"])

    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "payload": {"token": student_token}})
        ws.receive_json()  # auth.ok
        ws.receive_json()  # 初始快照（version 1）

        # 由 HTTP 請求觸發推播：驗證跨請求的推播能送達 WebSocket。
        response = client.post(
            "/api/teacher/activities",
            json={"group_names": ["甲", "乙"], "confirm_end_current": True},
            headers=auth_header(teacher_token),
        )
        assert response.status_code == 201

        event = ws.receive_json()
        assert event["type"] == "activity.state_changed"
        assert event["payload"]["activity_id"] == created["activity_id"]
        assert event["payload"]["status"] == "ENDED"
        assert event["payload"]["version"] == 2


def test_heartbeat_updates_last_seen(
    client: TestClient,
    auth_header: Header,
    student_token: str,
    seed_activity: Callable[..., Any],
    container: Any,
    clock: Any,
) -> None:
    activity = seed_activity(GROUPS)
    _join(client, auth_header(student_token), activity.join_code)
    participant = container.participant_registry.find_by_session(student_token)
    joined_seen = participant.last_seen

    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "payload": {"token": student_token}})
        ws.receive_json()
        ws.receive_json()
        clock.advance(10)
        ws.send_json({"type": "heartbeat", "payload": {}})
        # 送出一則未知訊息並等待其錯誤回覆，確保前一則 heartbeat 已被處理。
        ws.send_json({"type": "probe", "payload": {}})
        assert ws.receive_json()["payload"]["code"] == "UNKNOWN_MESSAGE"

    assert participant.last_seen == joined_seen + 10


def test_teacher_heartbeat_is_ignored(client: TestClient, teacher_token: str) -> None:
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "payload": {"token": teacher_token}})
        ws.receive_json()
        ws.send_json({"type": "heartbeat", "payload": {}})
        ws.send_json({"type": "probe", "payload": {}})
        # heartbeat 不會產生錯誤；下一則收到的就是 probe 的錯誤回覆。
        assert ws.receive_json()["payload"]["code"] == "UNKNOWN_MESSAGE"
