"""SC-005 測試（tasks T050、T067；FR-019）。

每一種被拒絕的作答情境都說明原因與修正方式，且不產生作答紀錄。2026-11-29 起（research R-37），
送出其他組已搶答的題目不是被拒絕的情境，而是照常保存。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient
from support.buzz_helpers import bearer, join_student, prepare_activity, start_buzz, submit

from quiz_app.domain.enums import Role


@dataclass(frozen=True)
class Case:
    name: str
    code: str
    status: int
    started: bool = True
    ended: bool = False
    joined: bool = True
    taken_by: str | None = None  # 送出前已送出第 4 題的組別
    number: int = 4
    answers: tuple[str, ...] = ("粒線體",)


CASES = [
    Case("未開始", "BUZZ_NOT_STARTED", 409, started=False),
    Case("已結束", "BUZZ_ENDED", 409, ended=True),
    Case("未加入組別", "NOT_IN_GROUP", 409, joined=False),
    Case("沒有這一題", "QUESTION_NOT_FOUND", 404, number=99),
    Case("子填空未填寫", "INCOMPLETE_ANSWER", 422, number=1, answers=("只填一個",)),
    Case("只有空白", "INCOMPLETE_ANSWER", 422, answers=("   ",)),
    Case("超過 200 字", "INVALID_ANSWER", 422, answers=("字" * 201,)),
    Case("本組已送出這一題", "ALREADY_SUBMITTED", 409, taken_by="第一組"),
]


def _record_state(container: Any, activity: Any) -> tuple[int, int] | None:
    board = container.buzz_repository.find_by_activity(activity.activity_id)
    if board is None:
        return None
    total = sum(len(board.submissions_of(q.number)) for q in board.questions)
    return board.version, total


@pytest.mark.parametrize("case", CASES, ids=[case.name for case in CASES])
def test_003_sc_005_every_rejection_explains_and_records_nothing(
    case: Case,
    client: TestClient,
    container: Any,
    clock: Any,
    teacher_token: str,
    make_token: Callable[[str], str],
) -> None:
    activity = prepare_activity(container, clock)
    sender = (
        join_student(client, container, activity, "第一組", "小明")
        if case.joined
        else make_token(Role.STUDENT.value)
    )
    if case.started:
        assert start_buzz(client, teacher_token).status_code == 200
    if case.taken_by is not None:
        first = join_student(client, container, activity, case.taken_by, "先搶到的人")
        assert submit(client, first, 4, ["先送出的答案"]).status_code == 200
    if case.ended:
        assert (
            client.post("/api/teacher/buzz/end", headers=bearer(teacher_token)).status_code == 200
        )
    before = _record_state(container, activity)

    response = submit(client, sender, case.number, list(case.answers))

    assert response.status_code == case.status
    error = response.json()["error"]
    assert error["code"] == case.code
    message: str = error["message"]
    assert message.endswith("。")
    assert any(word in message for word in ("請", "才能", "必須")), message  # 說明修正方式
    assert _record_state(container, activity) == before


def test_003_sc_005_a_question_won_by_another_group_is_not_rejected(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    """FR-010（2026-11-29）：第二組已搶答的題目，第一組照常送出並產生作答紀錄。"""
    activity = prepare_activity(container, clock)
    sender = join_student(client, container, activity, "第一組", "小明")
    first = join_student(client, container, activity, "第二組", "先搶到的人")
    assert start_buzz(client, teacher_token).status_code == 200
    assert submit(client, first, 4, ["先送出的答案"]).status_code == 200
    before = _record_state(container, activity)

    response = submit(client, sender, 4, ["粒線體"])

    assert response.status_code == 200
    assert before is not None
    assert _record_state(container, activity) == (before[0] + 1, before[1] + 1)
