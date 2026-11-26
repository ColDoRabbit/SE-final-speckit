"""004 效能：50 題 mapping／CSV 與重複寫回（SC-001、SC-004、SC-005）。"""

from __future__ import annotations

import asyncio
import time
import uuid
from typing import Any

from support.export_helpers import EXPORT_SOURCE

from quiz_app.domain.buzz import BlankAnswer, BuzzBoard, BuzzGroup, BuzzQuestion, Submission
from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.models import Activity
from quiz_app.domain.questions import Blank, CellPosition, Question, QuestionKind, QuestionSet
from quiz_app.services.result_csv_builder import ResultCsvBuilder


def _prepare_fifty(container: Any, clock: Any) -> tuple[Any, Activity]:
    teacher = container.session_store.create(Role.TEACHER)
    activity = Activity(
        str(uuid.uuid4()), "765432", ActivityStatus.ENDED, 52, clock.now(), [], clock.now()
    )
    questions = [
        Question(number, QuestionKind.SINGLE, [Blank(None, CellPosition(number + 5, 28), False)])
        for number in range(1, 51)
    ]
    question_set = QuestionSet(
        activity.activity_id, EXPORT_SOURCE, questions, clock.now(), True, None
    )
    group = BuzzGroup(str(uuid.uuid4()), "效能測試組")
    board = BuzzBoard(
        activity.activity_id,
        [BuzzQuestion(number, QuestionKind.SINGLE, [None]) for number in range(1, 51)],
        [group],
    )
    for number in range(1, 51):
        board.record(
            Submission(
                str(uuid.uuid4()),
                activity.activity_id,
                number,
                group.group_id,
                group.name,
                "fake-session",
                "測試學生",
                [BlankAnswer(None, f"答案 {number}")],
                clock.now(),
                board.next_sequence(),
            )
        )
    container.activity_repository.save_activity(activity)
    container.question_repository.save(question_set)
    container.buzz_repository.save(board)
    return teacher, activity


def test_004_sc_001_mapping_and_csv_for_fifty_questions_under_two_seconds(
    container: Any, clock: Any
) -> None:
    teacher, _ = _prepare_fifty(container, clock)
    started = time.perf_counter()
    context = container.result_export_service.export_context(teacher)
    document = ResultCsvBuilder().build(context)
    elapsed = time.perf_counter() - started

    assert len(context.results) == 50
    assert document.content.count("\r\n") == 51
    assert elapsed < 2.0, f"mapping 與 CSV 耗時 {elapsed:.3f} 秒"


def test_004_sc_004_repeated_fifty_question_export_uses_same_positions_under_ten_seconds(
    container: Any, clock: Any, fake_gateway: Any
) -> None:
    teacher, _ = _prepare_fifty(container, clock)
    started = time.perf_counter()
    summaries = [
        asyncio.run(container.result_export_service.export_to_sheet(teacher)) for _ in range(3)
    ]
    elapsed = time.perf_counter() - started

    assert [summary.written_cell_count for summary in summaries] == [50, 50, 50]
    assert fake_gateway.write_count == 3
    assert fake_gateway.writes == [fake_gateway.writes[0]] * 3
    assert elapsed < 10.0, f"3 次寫回耗時 {elapsed:.3f} 秒"
