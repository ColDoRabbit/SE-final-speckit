"""US2：角色、活動階段、資料完整性與當下寫入權限（AC-004～006、010～011；FR-001）。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from support.buzz_helpers import bearer
from support.export_helpers import prepare_export_scenario

from quiz_app.domain.buzz import BuzzQuestion
from quiz_app.domain.enums import ActivityStatus
from quiz_app.domain.errors import ErrorCode


def _export(client: TestClient, token: str) -> Any:
    return client.post("/api/teacher/buzz/results/export", headers=bearer(token))


def test_004_ac_004_write_permission_denied_has_instructions_and_no_side_effect(
    client: TestClient, container: Any, clock: Any, fake_gateway: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)
    fake_gateway.write_fail_with = ErrorCode.SHEET_WRITE_DENIED

    response = _export(client, scenario.teacher.token)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "SHEET_WRITE_DENIED"
    detail = response.json()["error"]["details"][0]["message"]
    assert fake_gateway.email in detail
    assert "編輯者" in detail
    assert fake_gateway.write_count == 1
    assert fake_gateway.writes == []


def test_004_ac_005_in_progress_activity_is_rejected_without_write(
    client: TestClient, container: Any, clock: Any, fake_gateway: Any
) -> None:
    scenario = prepare_export_scenario(container, clock, status=ActivityStatus.IN_PROGRESS)

    response = _export(client, scenario.teacher.token)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "RESULTS_NOT_AVAILABLE"
    # AC-005：說明必須先結束搶答
    assert "請先按「結束搶答」" in response.json()["error"]["details"][0]["message"]
    assert fake_gateway.write_count == 0


def test_004_ac_006_student_is_forbidden_without_leaking_results(
    client: TestClient, container: Any, clock: Any, fake_gateway: Any, student_token: str
) -> None:
    prepare_export_scenario(container, clock)

    response = _export(client, student_token)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"
    assert fake_gateway.write_count == 0
    for secret in ("Guided Notes", "學習單", "CPU", "AB6"):
        assert secret not in response.text


def _ended_before_start(container: Any, clock: Any) -> str:
    """準備中就結束：活動已結束，但從未開始搶答，因此沒有搶答結果。"""
    scenario = prepare_export_scenario(container, clock, started=False, with_winners=False)
    return scenario.teacher.token


def _replaced_by_new_activity(container: Any, clock: Any) -> str:
    """舊活動已結束且有結果，但老師之後建立了新活動；匯出目標是最近一場（新活動）。"""
    scenario = prepare_export_scenario(container, clock)
    container.activity_service.create_activity(
        scenario.teacher, ["第一組", "第二組"], confirm_end_current=False
    )
    return scenario.teacher.token


@pytest.mark.parametrize(
    ("method", "path"),
    [("POST", "/api/teacher/buzz/results/export"), ("GET", "/api/teacher/buzz/results.csv")],
    ids=["export", "csv"],
)
@pytest.mark.parametrize(
    ("arrange", "expected_detail"),
    [
        (_ended_before_start, "沒有開始搶答就結束了"),
        (_replaced_by_new_activity, "建立新活動後，先前活動的結果不能再匯出"),
    ],
    ids=["ended_before_start", "replaced_by_new_activity"],
)
def test_004_fr_001_activity_without_exportable_results_is_rejected(
    client: TestClient,
    container: Any,
    clock: Any,
    fake_gateway: Any,
    arrange: Callable[[Any, Any], str],
    expected_detail: str,
    method: str,
    path: str,
) -> None:
    token = arrange(container, clock)

    response = client.request(method, path, headers=bearer(token))

    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "RESULTS_NOT_AVAILABLE"
    assert error["details"][0]["field"] == "status"
    assert expected_detail in error["details"][0]["message"]
    assert fake_gateway.write_count == 0
    assert "CPU" not in response.text


def test_004_ac_010_mismatched_question_data_is_rejected_before_write(
    client: TestClient, container: Any, clock: Any, fake_gateway: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)
    scenario.board.questions[0] = BuzzQuestion(
        number=1,
        kind=scenario.board.questions[0].kind,
        blank_labels=[9],
    )

    response = _export(client, scenario.teacher.token)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "EXPORT_DATA_MISMATCH"
    assert fake_gateway.write_count == 0


def test_004_ac_011_stale_not_writable_snapshot_does_not_block_retry(
    client: TestClient, container: Any, clock: Any, fake_gateway: Any
) -> None:
    scenario = prepare_export_scenario(container, clock, writable=False)

    response = _export(client, scenario.teacher.token)

    assert response.status_code == 200
    assert fake_gateway.write_count == 1
    assert len(fake_gateway.writes) == 1
