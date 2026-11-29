"""004 匯出 context 與題號／label／位置完整對應（FR-001、FR-003～FR-005、FR-009）。"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest
from support.export_helpers import prepare_export_scenario

from quiz_app.domain.buzz import BlankAnswer, BuzzQuestion
from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.questions import Blank, CellPosition, Question
from quiz_app.services.result_export_service import ResultExportService


def _service(container: Any, fake_gateway: Any) -> ResultExportService:
    return ResultExportService(
        container.activity_repository,
        container.question_repository,
        container.buzz_repository,
        fake_gateway,
    )


def test_004_export_context_returns_aligned_latest_results(container, clock, fake_gateway) -> None:
    scenario = prepare_export_scenario(container, clock)

    context = _service(container, fake_gateway).export_context(scenario.teacher)

    assert context.activity is scenario.activity
    assert context.question_set is scenario.question_set
    assert [result.question.number for result in context.results] == [1, 2, 3]
    assert fake_gateway.write_count == 0


@pytest.mark.parametrize(
    ("status", "started", "expected_detail"),
    [
        (ActivityStatus.PREPARING, False, "仍在準備中，尚未開始搶答"),
        (ActivityStatus.IN_PROGRESS, True, "請先按「結束搶答」"),
        # FR-001：準備中就結束，從未開始搶答
        (ActivityStatus.ENDED, False, "沒有開始搶答就結束了"),
    ],
    ids=["preparing", "in_progress", "ended_before_start"],
)
def test_004_export_context_rejects_activity_without_results(
    container: Any,
    clock: Any,
    fake_gateway: Any,
    status: ActivityStatus,
    started: bool,
    expected_detail: str,
) -> None:
    scenario = prepare_export_scenario(
        container, clock, status=status, started=started, with_winners=False
    )

    with pytest.raises(DomainError) as caught:
        _service(container, fake_gateway).export_context(scenario.teacher)

    assert caught.value.code is ErrorCode.RESULTS_NOT_AVAILABLE
    # review #6：沿用錯誤碼，在 details 依階段說明原因與修正方式
    [detail] = caught.value.details
    assert detail.field == "status"
    assert expected_detail in detail.message
    assert fake_gateway.write_count == 0


def test_004_export_context_rejects_student(container, clock, fake_gateway) -> None:
    prepare_export_scenario(container, clock)
    student = container.session_store.create(Role.STUDENT)

    with pytest.raises(DomainError) as caught:
        _service(container, fake_gateway).export_context(student)

    assert caught.value.code is ErrorCode.FORBIDDEN


def test_004_export_context_requires_latest_activity(container, fake_gateway) -> None:
    teacher = container.session_store.create(Role.TEACHER)

    with pytest.raises(DomainError) as caught:
        _service(container, fake_gateway).export_context(teacher)

    assert caught.value.code is ErrorCode.NO_CURRENT_ACTIVITY


def test_004_export_context_rejects_missing_question_set(container, clock, fake_gateway) -> None:
    scenario = prepare_export_scenario(container, clock)
    container.question_repository._sets.clear()

    with pytest.raises(DomainError) as caught:
        _service(container, fake_gateway).export_context(scenario.teacher)

    assert caught.value.code is ErrorCode.EXPORT_DATA_MISMATCH
    assert fake_gateway.write_count == 0


def test_004_build_writes_maps_single_group_and_skips_unanswered(
    container: Any, clock: Any, fake_gateway: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)

    writes = _service(container, fake_gateway)._build_writes(
        scenario.question_set, scenario.board.results()
    )

    assert [(write.cell.to_a1(), write.text) for write in writes] == [
        ("AB6", "CPU"),
        ("AB10", "CPU"),
        ("AB11", "作業系統"),
    ]
    assert fake_gateway.write_count == 0


@pytest.mark.parametrize("mismatch", ["number", "kind", "labels", "answers", "activity", "cell"])
def test_004_ac_010_rejects_every_mapping_mismatch_before_gateway(
    container: Any, clock: Any, fake_gateway: Any, mismatch: str
) -> None:
    scenario = prepare_export_scenario(container, clock)
    if mismatch == "number":
        scenario.question_set.questions[2] = replace(scenario.question_set.questions[2], number=9)
    elif mismatch == "kind":
        scenario.board.questions[0] = replace(
            scenario.board.questions[0], kind=scenario.question_set.questions[1].kind
        )
    elif mismatch == "labels":
        scenario.board.questions[1] = BuzzQuestion(
            number=2, kind=scenario.board.questions[1].kind, blank_labels=[1, 3]
        )
    elif mismatch == "answers":
        winner = scenario.board.winner_of(2)
        assert winner is not None
        winner.answers[1] = BlankAnswer(3, winner.answers[1].text)
    elif mismatch == "activity":
        winner = scenario.board.winner_of(1)
        assert winner is not None
        scenario.board._submissions[1][0] = replace(winner, activity_id="other-activity")
    elif mismatch == "cell":
        third = scenario.question_set.questions[2]
        first_cell = scenario.question_set.questions[0].blanks[0].cell
        scenario.question_set.questions[2] = Question(
            third.number,
            third.kind,
            [Blank(None, CellPosition(first_cell.row, first_cell.column), False)],
        )

    with pytest.raises(DomainError) as caught:
        _service(container, fake_gateway).export_context(scenario.teacher)

    assert caught.value.code is ErrorCode.EXPORT_DATA_MISMATCH
    assert caught.value.details
    assert fake_gateway.write_count == 0
