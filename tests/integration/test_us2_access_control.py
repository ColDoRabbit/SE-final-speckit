"""存取控制整合測試（FR-013、FR-014、FR-019；AC-004、AC-011、AC-023；SC-005；憲章原則 IV）。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

Header = Callable[[str], dict[str, str]]
GROUPS = ["第一組", "第二組"]

# (方法, 路徑, JSON body, 錯誤角色)；路徑中的 {code} 以種子活動的代碼取代。
PROTECTED_ENDPOINTS: list[tuple[str, str, dict[str, Any] | None, str | None]] = [
    ("GET", "/api/teacher/activity", None, "STUDENT"),
    ("POST", "/api/teacher/activities", {"group_names": ["甲", "乙"]}, "STUDENT"),
    ("GET", "/api/activities/{code}/groups", None, "TEACHER"),
    (
        "POST",
        "/api/join",
        {"join_code": "{code}", "group_name": "第一組", "nickname": "小明"},
        "TEACHER",
    ),
    ("POST", "/api/leave", None, "TEACHER"),
    ("GET", "/api/sessions/me", None, None),
]


def _fill(value: Any, code: str) -> Any:
    if isinstance(value, str):
        return value.replace("{code}", code)
    if isinstance(value, dict):
        return {key: _fill(item, code) for key, item in value.items()}
    return value


def _assert_no_management_data(response: Any) -> None:
    text = response.text
    for marker in ("activity_id", "join_code", "groups", "第一組"):
        assert marker not in text


def test_ac_004_student_token_cannot_read_teacher_activity(
    client: TestClient, auth_header: Header, student_token: str, seed_activity: Callable[..., Any]
) -> None:
    seed_activity(GROUPS)
    response = client.get("/api/teacher/activity", headers=auth_header(student_token))
    assert response.status_code == 403
    assert response.json()["error"]["message"] == "權限不足。"
    assert "activity" not in response.json()
    _assert_no_management_data(response)


def test_ac_011_student_cannot_create_activity(
    client: TestClient, auth_header: Header, student_token: str, container: Any
) -> None:
    response = client.post(
        "/api/teacher/activities",
        json={"group_names": ["甲", "乙"]},
        headers=auth_header(student_token),
    )
    assert response.status_code == 403
    assert container.activity_repository.find_current_activity() is None


def test_ac_023_teacher_tab_does_not_grant_student_tab(
    client: TestClient, auth_header: Header, teacher_token: str, student_token: str
) -> None:
    # 同一瀏覽器的老師分頁已登入；學生分頁仍以自己的 token 判定（FR-019）。
    assert (
        client.get("/api/teacher/activity", headers=auth_header(teacher_token)).status_code == 200
    )
    response = client.get("/api/teacher/activity", headers=auth_header(student_token))
    assert response.status_code == 403


def test_teacher_page_shell_contains_no_activity_data(
    client: TestClient, seed_activity: Callable[..., Any]
) -> None:
    activity = seed_activity(GROUPS)
    response = client.get("/teacher")
    assert response.status_code == 200
    assert activity.join_code not in response.text
    assert "第一組" not in response.text


@pytest.mark.parametrize(("method", "path", "body", "wrong_role"), PROTECTED_ENDPOINTS)
def test_protected_endpoint_rejects_unauthorized(
    client: TestClient,
    make_token: Callable[[str], str],
    auth_header: Header,
    seed_activity: Callable[..., Any],
    method: str,
    path: str,
    body: dict[str, Any] | None,
    wrong_role: str | None,
) -> None:
    code = seed_activity(GROUPS).join_code
    url, payload = _fill(path, code), _fill(body, code)

    for headers in ({}, {"Authorization": "Bearer not-a-real-token"}, {"Authorization": "x"}):
        response = client.request(method, url, json=payload, headers=headers)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "UNAUTHENTICATED"
        _assert_no_management_data(response)

    if wrong_role is not None:
        response = client.request(
            method, url, json=payload, headers=auth_header(make_token(wrong_role))
        )
        assert response.status_code == 403
        assert response.json()["error"]["code"] == "FORBIDDEN"
        _assert_no_management_data(response)
