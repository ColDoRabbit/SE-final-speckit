"""US3 整合測試：老師查看組別與人數。

對應 FR-010 ~ FR-012、FR-014；AC-003、AC-011 ~ AC-014、AC-018、AC-022、AC-026。
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

Header = Callable[[str], dict[str, str]]
GROUPS = ["第一組", "第二組", "第三組"]


@pytest.fixture
def activity(seed_activity: Callable[..., Any]) -> Any:
    return seed_activity(GROUPS)


@pytest.fixture
def join(
    client: TestClient, auth_header: Header, make_token: Callable[[str], str], activity: Any
) -> Callable[..., str]:
    def _join(group: str = "第一組", nickname: str = "小明") -> str:
        token = make_token("STUDENT")
        response = client.post(
            "/api/join",
            json={"join_code": activity.join_code, "group_name": group, "nickname": nickname},
            headers=auth_header(token),
        )
        assert response.status_code == 200
        return token

    return _join


def _roster(client: TestClient, header: dict[str, str], activity_id: str) -> dict[str, Any]:
    response = client.get(f"/api/teacher/activities/{activity_id}/roster", headers=header)
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


def _counts(roster: dict[str, Any]) -> dict[str, int]:
    return {group["name"]: group["online_count"] for group in roster["groups"]}


def _open_teacher_socket(client: TestClient, teacher_token: str) -> Any:
    ws = client.websocket_connect("/ws")
    socket = ws.__enter__()
    socket.send_json({"type": "auth", "payload": {"token": teacher_token}})
    assert socket.receive_json()["type"] == "auth.ok"
    return ws, socket


def test_ac_003_two_groups_counts(
    client: TestClient,
    auth_header: Header,
    teacher_token: str,
    activity: Any,
    join: Callable[..., str],
) -> None:
    join("第一組")
    join("第二組")
    join("第二組")
    roster = _roster(client, auth_header(teacher_token), activity.activity_id)
    assert _counts(roster) == {"第一組": 1, "第二組": 2, "第三組": 0}


def test_ac_012_three_students_same_group(
    client: TestClient,
    auth_header: Header,
    teacher_token: str,
    activity: Any,
    join: Callable[..., str],
) -> None:
    for _ in range(3):
        join("第一組")
    assert _counts(_roster(client, auth_header(teacher_token), activity.activity_id))["第一組"] == 3


def test_ac_013_empty_group_listed_with_zero(
    client: TestClient, auth_header: Header, teacher_token: str, activity: Any
) -> None:
    roster = _roster(client, auth_header(teacher_token), activity.activity_id)
    assert [group["name"] for group in roster["groups"]] == GROUPS
    assert all(
        group["online_count"] == 0 and group["member_nicknames"] == [] for group in roster["groups"]
    )


def test_ac_018_nicknames_listed(
    client: TestClient,
    auth_header: Header,
    teacher_token: str,
    activity: Any,
    join: Callable[..., str],
) -> None:
    join("第一組", "小明")
    join("第一組", "小華")
    roster = _roster(client, auth_header(teacher_token), activity.activity_id)
    assert roster["groups"][0]["member_nicknames"] == ["小明", "小華"]


def test_ac_022_three_tabs_same_group_count_three(
    client: TestClient,
    auth_header: Header,
    teacher_token: str,
    activity: Any,
    join: Callable[..., str],
) -> None:
    # 同一瀏覽器的三個分頁＝三個不同 token（FR-019）。
    tokens = {join("第一組", f"分頁{i}") for i in range(3)}
    assert len(tokens) == 3
    assert _counts(_roster(client, auth_header(teacher_token), activity.activity_id))["第一組"] == 3


def test_teacher_gets_initial_roster_snapshot(
    client: TestClient, teacher_token: str, activity: Any, join: Callable[..., str]
) -> None:
    join("第二組", "小華")
    ws, socket = _open_teacher_socket(client, teacher_token)
    try:
        state = socket.receive_json()
        roster = socket.receive_json()
        assert state == {"type": "activity.state_changed", "payload": activity.to_state_payload()}
        assert roster["type"] == "roster.updated"
        assert roster["payload"]["activity_id"] == activity.activity_id
        assert _counts(roster["payload"]) == {"第一組": 0, "第二組": 1, "第三組": 0}
    finally:
        ws.__exit__(None, None, None)


def test_ac_014_leave_pushes_roster_update(
    client: TestClient,
    auth_header: Header,
    teacher_token: str,
    activity: Any,
    join: Callable[..., str],
) -> None:
    first = join("第一組", "小明")
    join("第一組", "小華")
    ws, socket = _open_teacher_socket(client, teacher_token)
    try:
        socket.receive_json()  # activity.state_changed
        assert _counts(socket.receive_json()["payload"])["第一組"] == 2
        assert client.post("/api/leave", headers=auth_header(first)).status_code == 204
        update = socket.receive_json()
        assert update["type"] == "roster.updated"
        assert _counts(update["payload"])["第一組"] == 1
        assert update["payload"]["groups"][0]["member_nicknames"] == ["小華"]
    finally:
        ws.__exit__(None, None, None)


def test_ac_026_closed_tab_expires_after_timeout(
    client: TestClient,
    container: Any,
    clock: Any,
    teacher_token: str,
    activity: Any,
    join: Callable[..., str],
) -> None:
    join("第一組", "小明")
    stays = join("第一組", "小華")
    ws, socket = _open_teacher_socket(client, teacher_token)
    try:
        socket.receive_json()
        assert _counts(socket.receive_json()["payload"])["第一組"] == 2
        clock.advance(20)
        container.membership_service.heartbeat(container.session_store.get(stays))
        clock.advance(11)  # 小明 31 秒未連繫（直接關閉分頁），小華 11 秒
        # 背景 PresenceSweeper（測試中每 0.05 秒掃描一次）推播人數變動。
        update = socket.receive_json()
        assert update["type"] == "roster.updated"
        assert _counts(update["payload"])["第一組"] == 1
        assert update["payload"]["groups"][0]["member_nicknames"] == ["小華"]
    finally:
        ws.__exit__(None, None, None)


def test_fr_022_ended_activity_counts_no_students(
    client: TestClient,
    auth_header: Header,
    teacher_token: str,
    activity: Any,
    join: Callable[..., str],
) -> None:
    student = join("第一組", "小明")
    created = client.post(
        "/api/teacher/activities",
        json={"group_names": ["甲", "乙"], "confirm_end_current": True},
        headers=auth_header(teacher_token),
    )
    assert created.status_code == 201

    roster = _roster(client, auth_header(teacher_token), activity.activity_id)
    assert _counts(roster) == {"第一組": 0, "第二組": 0, "第三組": 0}
    assert all(group["member_nicknames"] == [] for group in roster["groups"])

    me = client.get("/api/sessions/me", headers=auth_header(student)).json()
    assert me["participant"]["activity"]["status"] == "ENDED"
    assert me["participant"]["online"] is False


def test_ac_011_student_cannot_read_roster(
    client: TestClient, auth_header: Header, student_token: str, activity: Any
) -> None:
    response = client.get(
        f"/api/teacher/activities/{activity.activity_id}/roster", headers=auth_header(student_token)
    )
    assert response.status_code == 403
    assert "groups" not in response.text
    assert "第一組" not in response.text


def test_roster_requires_token(client: TestClient, activity: Any) -> None:
    response = client.get(f"/api/teacher/activities/{activity.activity_id}/roster")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"
