"""US1 整合測試：老師建立活動並設定組別（FR-002 ~ FR-005；AC-005 ~ AC-008、AC-027、AC-029）。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient

TEST_PASSCODE = "test-pass"
GROUPS = ["第一組", "第二組", "第三組"]

Header = Callable[[str], dict[str, str]]


def _login(client: TestClient) -> str:
    response = client.post("/api/sessions/teacher", json={"passcode": TEST_PASSCODE})
    assert response.status_code == 201
    return str(response.json()["token"])


def test_ac_008_wrong_passcode_rejected(client: TestClient) -> None:
    response = client.post("/api/sessions/teacher", json={"passcode": "wrong"})
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "WRONG_PASSCODE"
    assert response.json()["error"]["message"] == "老師通行碼錯誤。"
    assert "token" not in response.text


def test_passcode_not_configured_returns_503(clock: Any) -> None:
    from quiz_app.infra.settings import Settings
    from quiz_app.main import create_app

    app = create_app(Settings(_env_file=None, teacher_passcode=None), clock)  # type: ignore[call-arg]
    with TestClient(app) as client:
        response = client.post("/api/sessions/teacher", json={"passcode": "anything"})
    assert response.status_code == 503
    assert response.json()["error"]["message"] == "系統尚未設定老師通行碼，請聯絡管理者。"


def test_ac_005_create_activity_three_groups(client: TestClient, auth_header: Header) -> None:
    token = _login(client)
    response = client.post(
        "/api/teacher/activities", json={"group_names": GROUPS}, headers=auth_header(token)
    )
    assert response.status_code == 201
    activity = response.json()["activity"]
    assert activity["status"] == "PREPARING"
    assert len(activity["join_code"]) == 6
    assert [group["name"] for group in activity["groups"]] == GROUPS


def test_ac_006_duplicate_group_names_rejected(client: TestClient, auth_header: Header) -> None:
    token = _login(client)
    response = client.post(
        "/api/teacher/activities",
        json={"group_names": ["第一組", "第一組"]},
        headers=auth_header(token),
    )
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "INVALID_GROUPS"
    assert error["details"] == [{"field": "group_names[1]", "message": "組別名稱「第一組」重複。"}]
    current = client.get("/api/teacher/activity", headers=auth_header(token)).json()
    assert current == {"activity": None}


def test_ac_007_single_group_rejected(client: TestClient, auth_header: Header) -> None:
    token = _login(client)
    response = client.post(
        "/api/teacher/activities", json={"group_names": ["只有一組"]}, headers=auth_header(token)
    )
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "INVALID_GROUPS"
    assert "2" in error["details"][0]["message"]
    assert client.get("/api/teacher/activity", headers=auth_header(token)).json() == {
        "activity": None
    }


def test_ac_027_confirmed_create_ends_old_activity(
    client: TestClient, auth_header: Header, container: Any
) -> None:
    token = _login(client)
    first = client.post(
        "/api/teacher/activities", json={"group_names": GROUPS}, headers=auth_header(token)
    ).json()["activity"]
    second = client.post(
        "/api/teacher/activities",
        json={"group_names": ["甲", "乙"], "confirm_end_current": True},
        headers=auth_header(token),
    )
    assert second.status_code == 201
    old = container.activity_repository.find_activity_by_id(first["activity_id"])
    assert old.status == "ENDED"
    current = client.get("/api/teacher/activity", headers=auth_header(token)).json()["activity"]
    assert current["activity_id"] == second.json()["activity"]["activity_id"]
    assert [group["name"] for group in current["groups"]] == ["甲", "乙"]


def test_ac_029_unconfirmed_create_keeps_in_progress_activity(
    client: TestClient, auth_header: Header, seed_activity: Callable[..., Any], container: Any
) -> None:
    running = seed_activity(GROUPS, status="IN_PROGRESS")
    token = _login(client)
    response = client.post(
        "/api/teacher/activities", json={"group_names": ["甲", "乙"]}, headers=auth_header(token)
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CONFIRM_END_REQUIRED"
    assert running.status == "IN_PROGRESS"
    assert container.activity_repository.find_current_activity() is running


def test_current_activity_null_then_present(client: TestClient, auth_header: Header) -> None:
    token = _login(client)
    assert client.get("/api/teacher/activity", headers=auth_header(token)).json() == {
        "activity": None
    }
    created = client.post(
        "/api/teacher/activities", json={"group_names": GROUPS}, headers=auth_header(token)
    ).json()["activity"]
    current = client.get("/api/teacher/activity", headers=auth_header(token)).json()["activity"]
    assert current == created
