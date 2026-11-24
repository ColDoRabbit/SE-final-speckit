"""US3 契約測試（FR-010；SC-006；contracts/http-api.md、contracts/websocket.md）。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient

Header = Callable[[str], dict[str, str]]


def test_roster_shape_and_404(
    client: TestClient, auth_header: Header, teacher_token: str, seed_activity: Callable[..., Any]
) -> None:
    activity = seed_activity(["甲", "乙"])
    response = client.get(
        f"/api/teacher/activities/{activity.activity_id}/roster", headers=auth_header(teacher_token)
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"activity_id", "groups"}
    for group in body["groups"]:
        assert set(group) == {"group_id", "name", "online_count", "member_nicknames"}

    missing = client.get(
        "/api/teacher/activities/does-not-exist/roster", headers=auth_header(teacher_token)
    )
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "ACTIVITY_NOT_FOUND"


def test_roster_push_payload_equals_get_response(
    client: TestClient,
    auth_header: Header,
    teacher_token: str,
    student_token: str,
    seed_activity: Callable[..., Any],
) -> None:
    activity = seed_activity(["甲", "乙"])
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "payload": {"token": teacher_token}})
        ws.receive_json()  # auth.ok
        ws.receive_json()  # activity.state_changed
        ws.receive_json()  # 初始 roster.updated
        client.post(
            "/api/join",
            json={"join_code": activity.join_code, "group_name": "乙", "nickname": "小明"},
            headers=auth_header(student_token),
        )
        pushed = ws.receive_json()

    fetched = client.get(
        f"/api/teacher/activities/{activity.activity_id}/roster", headers=auth_header(teacher_token)
    ).json()
    assert pushed["type"] == "roster.updated"
    assert pushed["payload"] == fetched
