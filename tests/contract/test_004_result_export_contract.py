"""004 老師匯出 API 契約（contracts/http-api.md）。"""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient
from support.buzz_helpers import bearer
from support.export_helpers import prepare_export_scenario

from quiz_app.domain.enums import ActivityStatus
from quiz_app.domain.errors import ErrorCode

SUMMARY_KEYS = {
    "activity_id",
    "spreadsheet_title",
    "worksheet_title",
    "written_question_count",
    "written_cell_count",
}


def test_004_ac_001_sheet_export_response_matches_contract(
    client: TestClient, container: Any, clock: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)

    response = client.post(
        "/api/teacher/buzz/results/export", headers=bearer(scenario.teacher.token)
    )

    assert response.status_code == 200
    assert set(response.json()) == {"summary"}
    summary = response.json()["summary"]
    assert set(summary) == SUMMARY_KEYS
    assert summary == {
        "activity_id": scenario.activity.activity_id,
        "spreadsheet_title": "作業系統 Guided Notes",
        "worksheet_title": "學習單",
        "written_question_count": 2,
        "written_cell_count": 3,
    }
    serialized = response.text.lower()
    for forbidden in ("spreadsheet_id", "https://", "ab6", "cpu", "answers"):
        assert forbidden not in serialized


def _assert_error(response: Any, status: int, code: str) -> None:
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "details"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str)
    assert isinstance(body["error"]["details"], list)


def test_004_export_requires_authentication(client: TestClient) -> None:
    _assert_error(client.post("/api/teacher/buzz/results/export"), 401, "UNAUTHENTICATED")


def test_004_ac_005_student_export_error_has_no_result_data(
    client: TestClient, container: Any, clock: Any, student_token: str
) -> None:
    prepare_export_scenario(container, clock)

    response = client.post(
        "/api/teacher/buzz/results/export", headers=bearer(student_token)
    )

    _assert_error(response, 403, "FORBIDDEN")
    for forbidden in ("Guided Notes", "學習單", "CPU", "AB6", "spreadsheet"):
        assert forbidden not in response.text


def test_004_ac_006_ongoing_export_uses_error_contract(
    client: TestClient, container: Any, clock: Any
) -> None:
    scenario = prepare_export_scenario(container, clock, status=ActivityStatus.IN_PROGRESS)
    response = client.post(
        "/api/teacher/buzz/results/export", headers=bearer(scenario.teacher.token)
    )
    _assert_error(response, 409, "RESULTS_NOT_AVAILABLE")


def test_004_ac_004_permission_error_uses_error_contract(
    client: TestClient, container: Any, clock: Any, fake_gateway: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)
    fake_gateway.write_fail_with = ErrorCode.SHEET_WRITE_DENIED
    response = client.post(
        "/api/teacher/buzz/results/export", headers=bearer(scenario.teacher.token)
    )
    _assert_error(response, 422, "SHEET_WRITE_DENIED")


def test_004_write_unavailable_uses_error_contract(
    client: TestClient, container: Any, clock: Any, fake_gateway: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)
    fake_gateway.write_fail_with = ErrorCode.SHEET_WRITE_UNAVAILABLE
    response = client.post(
        "/api/teacher/buzz/results/export", headers=bearer(scenario.teacher.token)
    )
    _assert_error(response, 502, "SHEET_WRITE_UNAVAILABLE")

