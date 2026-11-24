"""子功能 002 契約測試：POST /api/teacher/questions/import。

依 specs/002-guided-notes-import/contracts/http-api.md。
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

import pytest
from conftest import SHEET_URL
from fastapi.testclient import TestClient

from quiz_app.domain.errors import ErrorCode

QUESTION_SET_KEYS = {
    "activity_id",
    "source",
    "imported_at",
    "writable",
    "service_account_email",
    "total",
    "missing_numbers",
    "questions",
}


def _assert_error_format(response: Any, code: str) -> None:
    body = response.json()
    assert set(body) == {"error"}
    error = body["error"]
    assert set(error) == {"code", "message", "details"}
    assert error["code"] == code
    assert isinstance(error["message"], str) and error["message"]
    assert isinstance(error["details"], list)
    for detail in error["details"]:
        assert set(detail) == {"field", "message"}


def test_import_success_matches_question_set_view(
    seed_activity: Callable[..., Any], teacher_token: str, import_questions: Any
) -> None:
    seed_activity(["第一組", "第二組"])
    response = import_questions(teacher_token)
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"question_set"}
    question_set = body["question_set"]
    assert set(question_set) == QUESTION_SET_KEYS
    assert set(question_set["source"]) == {"url", "spreadsheet_title", "worksheet_title"}
    assert question_set["source"]["url"] == SHEET_URL
    assert question_set["imported_at"].endswith("Z")
    datetime.fromisoformat(question_set["imported_at"])
    assert isinstance(question_set["writable"], bool)
    assert question_set["service_account_email"] is None
    assert question_set["total"] == len(question_set["questions"]) == 6
    assert question_set["missing_numbers"] == []
    for question in question_set["questions"]:
        assert set(question) == {"number", "kind", "blank_count", "uses_fallback"}
        assert question["kind"] in {"SINGLE", "GROUP"}


def test_missing_sheet_url_is_invalid_request(
    seed_activity: Callable[..., Any],
    teacher_token: str,
    client: TestClient,
    auth_header: Callable[[str], dict[str, str]],
) -> None:
    seed_activity(["第一組", "第二組"])
    response = client.post(
        "/api/teacher/questions/import", json={}, headers=auth_header(teacher_token)
    )
    assert response.status_code == 422
    _assert_error_format(response, "INVALID_REQUEST")


def test_activity_is_checked_before_url(
    seed_activity: Callable[..., Any], teacher_token: str, import_questions: Any
) -> None:
    seed_activity(["第一組", "第二組"], status="IN_PROGRESS")
    response = import_questions(teacher_token, "https://example.com")
    assert response.status_code == 409
    _assert_error_format(response, "ACTIVITY_NOT_PREPARING")


def test_role_is_checked_before_url(
    seed_activity: Callable[..., Any], student_token: str, import_questions: Any
) -> None:
    seed_activity(["第一組", "第二組"])
    response = import_questions(student_token, "https://example.com")
    assert response.status_code == 403
    _assert_error_format(response, "FORBIDDEN")


@pytest.mark.parametrize(
    ("code", "status"),
    [
        (ErrorCode.GOOGLE_NOT_CONFIGURED, 503),
        (ErrorCode.SHEET_NOT_FOUND, 422),
        (ErrorCode.SHEET_ACCESS_DENIED, 422),
        (ErrorCode.SHEET_UNAVAILABLE, 502),
        (ErrorCode.WORKSHEET_NOT_FOUND, 422),
    ],
)
def test_gateway_errors_use_error_format(
    seed_activity: Callable[..., Any],
    teacher_token: str,
    import_questions: Any,
    fake_gateway: Any,
    code: ErrorCode,
    status: int,
) -> None:
    seed_activity(["第一組", "第二組"])
    fake_gateway.fail_with = code
    response = import_questions(teacher_token)
    assert response.status_code == status
    _assert_error_format(response, code.value)


# ---------- GET /api/teacher/questions（US-02） ----------


def test_get_list_null_when_not_imported(
    seed_activity: Callable[..., Any],
    teacher_token: str,
    client: TestClient,
    auth_header: Callable[[str], dict[str, str]],
) -> None:
    seed_activity(["第一組", "第二組"])
    response = client.get("/api/teacher/questions", headers=auth_header(teacher_token))
    assert response.status_code == 200
    assert response.json() == {"question_set": None}


@pytest.mark.parametrize("writable", [True, False])
def test_get_list_matches_question_set_view(
    seed_activity: Callable[..., Any],
    teacher_token: str,
    import_questions: Any,
    fake_gateway: Any,
    client: TestClient,
    auth_header: Callable[[str], dict[str, str]],
    writable: bool,
) -> None:
    seed_activity(["第一組", "第二組"])
    fake_gateway.writable = writable
    import_questions(teacher_token)
    response = client.get("/api/teacher/questions", headers=auth_header(teacher_token))
    assert response.status_code == 200
    question_set = response.json()["question_set"]
    assert set(question_set) == QUESTION_SET_KEYS
    assert question_set["writable"] is writable
    if writable:
        assert question_set["service_account_email"] is None
    else:
        assert isinstance(question_set["service_account_email"], str)


def test_get_list_forbidden_for_student(
    seed_activity: Callable[..., Any],
    student_token: str,
    client: TestClient,
    auth_header: Callable[[str], dict[str, str]],
) -> None:
    seed_activity(["第一組", "第二組"])
    response = client.get("/api/teacher/questions", headers=auth_header(student_token))
    assert response.status_code == 403
    _assert_error_format(response, "FORBIDDEN")
