"""子功能 004 匯出測試資料：建立同一活動的題目位置與搶答結果（tasks T002）。"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from quiz_app.domain.buzz import (
    BlankAnswer,
    BuzzBoard,
    BuzzGroup,
    BuzzQuestion,
    Submission,
)
from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.models import Activity, Session
from quiz_app.domain.questions import (
    Blank,
    CellPosition,
    Question,
    QuestionKind,
    QuestionSet,
    SheetSource,
)

EXPORT_SOURCE = SheetSource(
    url="https://docs.google.com/spreadsheets/d/1FakeSpreadsheetId0123456789abcdefghijklmnop/edit",
    spreadsheet_id="1FakeSpreadsheetId0123456789abcdefghijklmnop",
    spreadsheet_title="作業系統 Guided Notes",
    worksheet_id=321,
    worksheet_title="學習單",
)


@dataclass(frozen=True)
class ExportScenario:
    """一場可匯出的活動，以及相同 activity id 的題目集與搶答總覽。"""

    teacher: Session
    activity: Activity
    question_set: QuestionSet
    board: BuzzBoard


def prepare_export_scenario(
    container: Any,
    clock: Any,
    *,
    status: ActivityStatus = ActivityStatus.ENDED,
    writable: bool = True,
    with_winners: bool = True,
    started: bool = True,
    with_late_submissions: bool = False,
) -> ExportScenario:
    """建立單題、兩格題組與未搶答題；位置刻意放在插入列後的 AB 欄。

    `started=False` 搭配 `ActivityStatus.ENDED` 代表準備中就結束、從未開始搶答（FR-001）。
    `with_late_submissions=True` 在搶答成功的作答之後，再保存第二組對第 1、2 題的作答（含
    `LATE-MARKER`）；依 003 的 2026-11-29 修正，這些作答不是搶答成功，不得寫回或匯出
    （003 FR-016、AC-031）。
    """
    teacher = container.session_store.create(Role.TEACHER)
    groups = [
        BuzzGroup(group_id=str(uuid.uuid4()), name="第一組"),
        BuzzGroup(group_id=str(uuid.uuid4()), name="第二組"),
    ]
    activity = Activity(
        activity_id=str(uuid.uuid4()),
        join_code=_unused_join_code(container),
        status=status,
        version=3,
        created_at=clock.now(),
        groups=[],
        started_at=clock.now() if started and status is not ActivityStatus.PREPARING else None,
    )
    questions = [
        Question(1, QuestionKind.SINGLE, [Blank(None, CellPosition(6, 28), False)]),
        Question(
            2,
            QuestionKind.GROUP,
            [
                Blank(1, CellPosition(10, 28), False),
                Blank(2, CellPosition(11, 28), False),
            ],
        ),
        Question(3, QuestionKind.SINGLE, [Blank(None, CellPosition(15, 28), False)]),
    ]
    question_set = QuestionSet(
        activity_id=activity.activity_id,
        source=EXPORT_SOURCE,
        questions=questions,
        imported_at=clock.now(),
        writable=writable,
        service_account_email=None if writable else "quiz-app@example.iam.gserviceaccount.com",
    )
    board = BuzzBoard(
        activity_id=activity.activity_id,
        questions=[
            BuzzQuestion(1, QuestionKind.SINGLE, [None]),
            BuzzQuestion(2, QuestionKind.GROUP, [1, 2]),
            BuzzQuestion(3, QuestionKind.SINGLE, [None]),
        ],
        groups=groups,
    )
    if with_winners:
        _record(board, activity.activity_id, groups[0], 1, [BlankAnswer(None, "CPU")], clock)
        _record(
            board,
            activity.activity_id,
            groups[0],
            2,
            [BlankAnswer(1, "CPU"), BlankAnswer(2, "作業系統")],
            clock,
        )
    if with_late_submissions:
        late = [BlankAnswer(None, "LATE-MARKER-1")]
        _record(board, activity.activity_id, groups[1], 1, late, clock)
        late_group = [BlankAnswer(1, "LATE-MARKER-2a"), BlankAnswer(2, "LATE-MARKER-2b")]
        _record(board, activity.activity_id, groups[1], 2, late_group, clock)

    container.activity_repository.save_activity(activity)
    container.question_repository.save(question_set)
    container.buzz_repository.save(board)
    return ExportScenario(teacher, activity, question_set, board)


def _record(
    board: BuzzBoard,
    activity_id: str,
    group: BuzzGroup,
    question_number: int,
    answers: list[BlankAnswer],
    clock: Any,
) -> None:
    board.record(
        Submission(
            submission_id=str(uuid.uuid4()),
            activity_id=activity_id,
            question_number=question_number,
            group_id=group.group_id,
            group_name=group.name,
            session_token="fake-student-session",
            nickname="測試學生",
            answers=answers,
            received_at=clock.now(),
            sequence=board.next_sequence(),
        )
    )


def _unused_join_code(container: Any) -> str:
    used = container.activity_repository.used_join_codes()
    for number in range(700000, 1000000):
        code = f"{number:06d}"
        if code not in used:
            return code
    raise AssertionError("沒有可用的活動代碼")
