"""US2 契約測試（FR-006、FR-019；SC-006；contracts/http-api.md）。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

Header = Callable[[str], dict[str, str]]
GROUPS = ["第一組", "第二組"]


def _assert_error(response: Any, status: int, code: str) -> None:
    assert response.status_code == status
    error = response.json()["error"]
    assert set(error) == {"code", "message", "details"}
    assert error["code"] == code
    assert any("一" <= ch <= "鿿" for ch in error["message"])  # 繁體中文訊息


def test_student_session_201(client: TestClient) -> None:
    response = client.post("/api/sessions/student")
    assert response.status_code == 201
    assert set(response.json()) == {"token", "role"}
    assert response.json()["role"] == "STUDENT"


def test_sessions_me_shape(
    client: TestClient, auth_header: Header, student_token: str, seed_activity: Callable[..., Any]
) -> None:
    activity = seed_activity(GROUPS)
    client.post(
        "/api/join",
        json={"join_code": activity.join_code, "group_name": "第一組", "nickname": "小明"},
        headers=auth_header(student_token),
    )
    body = client.get("/api/sessions/me", headers=auth_header(student_token)).json()
    assert set(body) == {"role", "participant"}
    assert set(body["participant"]) == {"activity", "group", "nickname", "online"}
    # results_available 為子功能 003 的擴充（003 contracts「001 端點的調整」）
    assert set(body["participant"]["activity"]) == {
        "activity_id",
        "join_code",
        "status",
        "version",
        "results_available",
    }
    assert set(body["participant"]["group"]) == {"group_id", "name"}


def test_sessions_me_401(client: TestClient) -> None:
    _assert_error(client.get("/api/sessions/me"), 401, "UNAUTHENTICATED")


def test_groups_200_and_errors(
    client: TestClient, auth_header: Header, student_token: str, seed_activity: Callable[..., Any]
) -> None:
    header = auth_header(student_token)
    activity = seed_activity(GROUPS)
    ok = client.get(f"/api/activities/{activity.join_code}/groups", headers=header)
    assert ok.status_code == 200
    assert set(ok.json()) == {"status", "groups"}
    assert all(set(group) == {"group_id", "name"} for group in ok.json()["groups"])

    ended = seed_activity(GROUPS, status="ENDED")
    _assert_error(
        client.get("/api/activities/12ab/groups", headers=header), 422, "INVALID_JOIN_CODE"
    )
    _assert_error(
        client.get("/api/activities/999999/groups", headers=header), 404, "ACTIVITY_NOT_FOUND"
    )
    _assert_error(
        client.get(f"/api/activities/{ended.join_code}/groups", headers=header),
        410,
        "ACTIVITY_ENDED",
    )


@pytest.mark.parametrize(
    ("join_code", "group_name", "nickname", "status", "code"),
    [
        ("12ab", "第一組", "小明", 422, "INVALID_JOIN_CODE"),
        ("999999", "第一組", "小明", 404, "ACTIVITY_NOT_FOUND"),
        ("{code}", "", "小明", 422, "GROUP_REQUIRED"),
        ("{code}", "第九組", "小明", 404, "GROUP_NOT_FOUND"),
        ("{code}", "第一組", "", 422, "INVALID_NICKNAME"),
        ("{code}", "第一組", "暱" * 21, 422, "INVALID_NICKNAME"),
    ],
)
def test_join_errors_follow_check_order_table(
    client: TestClient,
    auth_header: Header,
    student_token: str,
    seed_activity: Callable[..., Any],
    join_code: str,
    group_name: str,
    nickname: str,
    status: int,
    code: str,
) -> None:
    activity = seed_activity(GROUPS)
    response = client.post(
        "/api/join",
        json={
            "join_code": join_code.replace("{code}", activity.join_code),
            "group_name": group_name,
            "nickname": nickname,
        },
        headers=auth_header(student_token),
    )
    _assert_error(response, status, code)


def test_join_ended_and_locked(
    client: TestClient, auth_header: Header, student_token: str, seed_activity: Callable[..., Any]
) -> None:
    header = auth_header(student_token)
    ended = seed_activity(GROUPS, status="ENDED")
    body = {"join_code": ended.join_code, "group_name": "第一組", "nickname": "小明"}
    _assert_error(client.post("/api/join", json=body, headers=header), 410, "ACTIVITY_ENDED")

    running = seed_activity(GROUPS, status="IN_PROGRESS")
    body = {"join_code": running.join_code, "group_name": "第一組", "nickname": "小明"}
    assert client.post("/api/join", json=body, headers=header).status_code == 200
    body["group_name"] = "第二組"
    _assert_error(client.post("/api/join", json=body, headers=header), 409, "GROUP_LOCKED")


def test_join_200_shape_and_leave_204(
    client: TestClient, auth_header: Header, student_token: str, seed_activity: Callable[..., Any]
) -> None:
    activity = seed_activity(GROUPS)
    response = client.post(
        "/api/join",
        json={"join_code": activity.join_code, "group_name": "第一組", "nickname": "小明"},
        headers=auth_header(student_token),
    )
    assert response.status_code == 200
    assert set(response.json()) == {"activity", "group", "nickname"}
    leave = client.post("/api/leave", headers=auth_header(student_token))
    assert leave.status_code == 204
    assert leave.content == b""
