"""US2 整合測試：學生選擇組別進入活動（FR-006 ~ FR-009、FR-015 ~ FR-017、FR-021）。"""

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


def _join(
    client: TestClient,
    header: dict[str, str],
    code: str,
    group: str = "第一組",
    nickname: str = "小明",
) -> Any:
    return client.post(
        "/api/join",
        json={"join_code": code, "group_name": group, "nickname": nickname},
        headers=header,
    )


def _error(response: Any) -> dict[str, Any]:
    body: dict[str, Any] = response.json()["error"]
    return body


def test_ac_001_join_existing_group(
    client: TestClient, auth_header: Header, student_token: str, activity: Any
) -> None:
    response = _join(client, auth_header(student_token), activity.join_code)
    assert response.status_code == 200
    body = response.json()
    assert body["group"]["name"] == "第一組"
    assert body["nickname"] == "小明"
    assert body["activity"]["join_code"] == activity.join_code


def test_ac_002_missing_group_rejected(
    client: TestClient, auth_header: Header, student_token: str, activity: Any
) -> None:
    response = _join(client, auth_header(student_token), activity.join_code, group="")
    assert response.status_code == 422
    assert _error(response)["code"] == "GROUP_REQUIRED"
    assert _error(response)["message"] == "請選擇組別。"


def test_ac_009_unknown_group_rejected(
    client: TestClient, auth_header: Header, student_token: str, activity: Any
) -> None:
    response = _join(client, auth_header(student_token), activity.join_code, group="第九組")
    assert response.status_code == 404
    assert _error(response)["code"] == "GROUP_NOT_FOUND"
    assert "第九組" in _error(response)["details"][0]["message"]


def test_ac_010_wrong_join_code_rejected(
    client: TestClient, auth_header: Header, student_token: str, activity: Any
) -> None:
    response = _join(client, auth_header(student_token), "999999")
    assert response.status_code == 404
    assert _error(response)["code"] == "ACTIVITY_NOT_FOUND"


def test_ac_010_malformed_join_code_rejected(
    client: TestClient, auth_header: Header, student_token: str, activity: Any
) -> None:
    response = _join(client, auth_header(student_token), "12ab")
    assert response.status_code == 422
    assert _error(response)["code"] == "INVALID_JOIN_CODE"


def test_ac_015_join_in_progress_activity(
    client: TestClient, auth_header: Header, student_token: str, seed_activity: Callable[..., Any]
) -> None:
    running = seed_activity(GROUPS, status="IN_PROGRESS")
    assert _join(client, auth_header(student_token), running.join_code).status_code == 200


def test_ac_016_join_ended_activity_rejected(
    client: TestClient, auth_header: Header, student_token: str, seed_activity: Callable[..., Any]
) -> None:
    ended = seed_activity(GROUPS, status="ENDED")
    response = _join(client, auth_header(student_token), ended.join_code)
    assert response.status_code == 410
    assert _error(response)["message"] == "活動已結束，無法加入。"


def test_ac_017_empty_nickname_rejected(
    client: TestClient, auth_header: Header, student_token: str, activity: Any
) -> None:
    response = _join(client, auth_header(student_token), activity.join_code, nickname="")
    assert response.status_code == 422
    error = _error(response)
    assert error["code"] == "INVALID_NICKNAME"
    # AC-017 要求畫面顯示「請輸入暱稱」：此說明放在 details（/speckit-analyze 第三輪 L1）。
    assert error["details"] == [{"field": "nickname", "message": "請輸入暱稱。"}]


def test_ac_019_switch_group_while_preparing(
    client: TestClient, auth_header: Header, student_token: str, activity: Any
) -> None:
    header = auth_header(student_token)
    _join(client, header, activity.join_code, group="第一組")
    response = _join(client, header, activity.join_code, group="第二組")
    assert response.status_code == 200
    assert response.json()["group"]["name"] == "第二組"


def test_ac_020_switch_group_while_in_progress_rejected(
    client: TestClient, auth_header: Header, student_token: str, activity: Any
) -> None:
    header = auth_header(student_token)
    _join(client, header, activity.join_code, group="第一組")
    activity.status = "IN_PROGRESS"
    response = _join(client, header, activity.join_code, group="第二組")
    assert response.status_code == 409
    assert _error(response)["message"] == "活動已開始，無法更換組別。"
    me = client.get("/api/sessions/me", headers=header).json()
    assert me["participant"]["group"]["name"] == "第一組"


def test_fr_017_rejoin_after_leave_while_in_progress_only_original_group(
    client: TestClient, auth_header: Header, student_token: str, activity: Any
) -> None:
    header = auth_header(student_token)
    assert _join(client, header, activity.join_code, group="第一組").status_code == 200
    activity.status = "IN_PROGRESS"
    assert client.post("/api/leave", headers=header).status_code == 204

    other = _join(client, header, activity.join_code, group="第二組")
    assert other.status_code == 409
    assert _error(other)["code"] == "GROUP_LOCKED"
    assert _error(other)["message"] == "活動已開始，無法更換組別。"

    original = _join(client, header, activity.join_code, group="第一組")
    assert original.status_code == 200
    me = client.get("/api/sessions/me", headers=header).json()
    assert me["participant"]["group"]["name"] == "第一組"
    assert me["participant"]["online"] is True


def test_ac_028_duplicate_nickname_allowed(
    client: TestClient,
    auth_header: Header,
    make_token: Callable[[str], str],
    activity: Any,
    container: Any,
) -> None:
    for _ in range(2):
        token = make_token("STUDENT")
        assert _join(client, auth_header(token), activity.join_code).status_code == 200
    assert len(container.participant_registry.list_by_activity(activity.activity_id)) == 2


def test_refresh_keeps_identity_via_sessions_me(
    client: TestClient, auth_header: Header, student_token: str, activity: Any
) -> None:
    header = auth_header(student_token)
    _join(client, header, activity.join_code, group="第二組", nickname="小華")
    me = client.get("/api/sessions/me", headers=header).json()
    assert me["role"] == "STUDENT"
    assert me["participant"]["group"]["name"] == "第二組"
    assert me["participant"]["nickname"] == "小華"
    assert me["participant"]["online"] is True


def test_sessions_me_without_participant(
    client: TestClient, auth_header: Header, student_token: str, teacher_token: str
) -> None:
    assert client.get("/api/sessions/me", headers=auth_header(student_token)).json() == {
        "role": "STUDENT",
        "participant": None,
    }
    assert client.get("/api/sessions/me", headers=auth_header(teacher_token)).json() == {
        "role": "TEACHER",
        "participant": None,
    }


def test_leave_is_idempotent(
    client: TestClient, auth_header: Header, student_token: str, activity: Any
) -> None:
    header = auth_header(student_token)
    assert client.post("/api/leave", headers=header).status_code == 204
    _join(client, header, activity.join_code)
    assert client.post("/api/leave", headers=header).status_code == 204
    assert client.post("/api/leave", headers=header).status_code == 204
    me = client.get("/api/sessions/me", headers=header).json()
    assert me["participant"]["online"] is False


def test_groups_list_for_join_code(
    client: TestClient, auth_header: Header, student_token: str, activity: Any
) -> None:
    response = client.get(
        f"/api/activities/{activity.join_code}/groups", headers=auth_header(student_token)
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "PREPARING"
    assert [group["name"] for group in body["groups"]] == GROUPS
