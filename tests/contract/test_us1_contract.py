"""US1 契約測試（FR-002 ~ FR-004；SC-006；contracts/http-api.md）。"""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

Header = Callable[[str], dict[str, str]]


def _assert_error(response: Any, status: int, code: str) -> None:
    assert response.status_code == status
    body = response.json()
    assert set(body["error"]) == {"code", "message", "details"}
    assert body["error"]["code"] == code
    assert body["error"]["message"]


def _assert_activity_view(activity: dict[str, Any]) -> None:
    assert set(activity) == {
        "activity_id",
        "join_code",
        "status",
        "version",
        "results_available",  # 子功能 003 擴充（003 contracts「001 端點的調整」）
        "created_at",
        "groups",
    }
    assert re.fullmatch(r"\d{6}", activity["join_code"])
    assert activity["status"] in {"PREPARING", "IN_PROGRESS", "ENDED"}
    assert isinstance(activity["version"], int)
    for group in activity["groups"]:
        assert set(group) == {"group_id", "name"}


def test_teacher_login_201_shape(client: TestClient) -> None:
    response = client.post("/api/sessions/teacher", json={"passcode": "test-pass"})
    assert response.status_code == 201
    assert set(response.json()) == {"token", "role"}
    assert response.json()["role"] == "TEACHER"


def test_teacher_login_401(client: TestClient) -> None:
    _assert_error(
        client.post("/api/sessions/teacher", json={"passcode": "x"}), 401, "WRONG_PASSCODE"
    )


@pytest.mark.parametrize("body", [{}, {"passcode": ""}])
def test_teacher_login_422(client: TestClient, body: dict[str, str]) -> None:
    response = client.post("/api/sessions/teacher", json=body)
    _assert_error(response, 422, "INVALID_REQUEST")
    assert response.json()["error"]["details"][0]["field"] == "passcode"


def test_teacher_login_503(clock: Any) -> None:
    from quiz_app.infra.settings import Settings
    from quiz_app.main import create_app

    app = create_app(Settings(_env_file=None, teacher_passcode=""), clock)  # type: ignore[call-arg]
    with TestClient(app) as client:
        response = client.post("/api/sessions/teacher", json={"passcode": "x"})
    _assert_error(response, 503, "PASSCODE_NOT_CONFIGURED")


def test_current_activity_shape(
    client: TestClient, auth_header: Header, teacher_token: str
) -> None:
    empty = client.get("/api/teacher/activity", headers=auth_header(teacher_token))
    assert empty.status_code == 200
    assert empty.json() == {"activity": None}

    client.post(
        "/api/teacher/activities",
        json={"group_names": ["甲", "乙"]},
        headers=auth_header(teacher_token),
    )
    present = client.get("/api/teacher/activity", headers=auth_header(teacher_token)).json()
    assert set(present) == {"activity"}
    _assert_activity_view(present["activity"])


def test_create_activity_201_409_422(
    client: TestClient, auth_header: Header, teacher_token: str
) -> None:
    created = client.post(
        "/api/teacher/activities",
        json={"group_names": ["甲", "乙"]},
        headers=auth_header(teacher_token),
    )
    assert created.status_code == 201
    assert set(created.json()) == {"activity"}
    _assert_activity_view(created.json()["activity"])

    _assert_error(
        client.post(
            "/api/teacher/activities",
            json={"group_names": ["丙", "丁"]},
            headers=auth_header(teacher_token),
        ),
        409,
        "CONFIRM_END_REQUIRED",
    )
    _assert_error(
        client.post(
            "/api/teacher/activities",
            json={"group_names": ["丙"], "confirm_end_current": True},
            headers=auth_header(teacher_token),
        ),
        422,
        "INVALID_GROUPS",
    )
    _assert_error(
        client.post(
            "/api/teacher/activities",
            json={"group_names": "not-a-list"},
            headers=auth_header(teacher_token),
        ),
        422,
        "INVALID_REQUEST",
    )
