"""ActivityService 開始與結束搶答的單元測試（FR-001 ~ FR-003；AC-008、AC-009；tasks T015）。"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.models import Activity, Group, Session
from quiz_app.domain.questions import (
    Blank,
    CellPosition,
    Question,
    QuestionKind,
    QuestionSet,
    SheetSource,
)
from quiz_app.realtime.events import Audience, EventType, ServerEvent
from quiz_app.repositories.activity_repository import ActivityRepository
from quiz_app.repositories.buzz_repository import BuzzRepository
from quiz_app.repositories.participant_registry import ParticipantRegistry
from quiz_app.repositories.question_repository import QuestionRepository
from quiz_app.services.activity_service import ActivityService
from quiz_app.services.input_validator import InputValidator
from quiz_app.services.membership_service import MembershipService

CREATED = datetime(2026, 11, 25, 8, 0, tzinfo=UTC)
NOW = datetime(2026, 11, 25, 8, 30, tzinfo=UTC)
TEACHER = Session(token="t", role=Role.TEACHER, created_at=CREATED)
STUDENT = Session(token="s", role=Role.STUDENT, created_at=CREATED)
SOURCE = SheetSource("https://example.invalid", "abc", "學習單", 0, "工作表1")


class _Clock:
    def now(self) -> datetime:
        return NOW

    def monotonic(self) -> float:
        return 0.0


class FakePublisher:
    def __init__(self) -> None:
        self.published: list[tuple[ServerEvent, Audience]] = []

    def publish(self, event: ServerEvent, audience: Audience) -> None:
        self.published.append((event, audience))


class _Fixture:
    def __init__(self) -> None:
        self.activities = ActivityRepository()
        self.questions = QuestionRepository()
        self.boards = BuzzRepository()
        self.publisher = FakePublisher()
        validator = InputValidator()
        membership = MembershipService(
            self.activities, ParticipantRegistry(), validator, self.publisher, _Clock()
        )
        self.service = ActivityService(
            self.activities,
            validator,
            self.publisher,
            _Clock(),
            membership,
            question_repository=self.questions,
            buzz_repository=self.boards,
        )

    def add_activity(self, status: ActivityStatus = ActivityStatus.PREPARING) -> Activity:
        activity = Activity(
            activity_id=f"a{len(self.activities.used_join_codes()) + 1}",
            join_code=f"{100001 + len(self.activities.used_join_codes()):06d}",
            status=status,
            version=1,
            created_at=CREATED,
            groups=[Group("g1", "第一組"), Group("g2", "第二組"), Group("g3", "第三組")],
        )
        self.activities.save_activity(activity)
        return activity

    def add_questions(self, activity: Activity) -> None:
        group_question = Question(
            1,
            QuestionKind.GROUP,
            [Blank(1, CellPosition(5, 4), False), Blank(2, CellPosition(6, 4), False)],
        )
        single_question = Question(2, QuestionKind.SINGLE, [Blank(None, CellPosition(8, 4), False)])
        self.questions.save(
            QuestionSet(
                activity.activity_id,
                SOURCE,
                [group_question, single_question],
                CREATED,
                True,
                None,
            )
        )


def _code(caught: pytest.ExceptionInfo[DomainError]) -> ErrorCode:
    return caught.value.code


def test_003_start_without_activity() -> None:
    fixture = _Fixture()
    with pytest.raises(DomainError) as caught:
        fixture.service.start_buzz(TEACHER)
    assert _code(caught) == ErrorCode.NO_CURRENT_ACTIVITY
    assert fixture.publisher.published == []


@pytest.mark.parametrize(
    ("status", "phase"),
    [(ActivityStatus.IN_PROGRESS, "進行中"), (ActivityStatus.ENDED, "已結束")],
)
def test_003_start_rejected_when_not_preparing(status: ActivityStatus, phase: str) -> None:
    """AC-009：說明目前階段，活動與 version 不變；階段檢查先於題目檢查。"""
    fixture = _Fixture()
    activity = fixture.add_activity(status)  # 沒有題目也應先回報階段
    with pytest.raises(DomainError) as caught:
        fixture.service.start_buzz(TEACHER)
    assert _code(caught) == ErrorCode.BUZZ_ALREADY_STARTED
    assert [d.message for d in caught.value.details] == [f"目前階段：{phase}"]
    assert activity.status == status
    assert activity.version == 1
    assert fixture.boards.find_by_activity(activity.activity_id) is None
    assert fixture.publisher.published == []


def test_003_start_without_questions() -> None:
    """AC-008：沒有匯入題目時拒絕，活動仍為準備中。"""
    fixture = _Fixture()
    activity = fixture.add_activity()
    with pytest.raises(DomainError) as caught:
        fixture.service.start_buzz(TEACHER)
    assert _code(caught) == ErrorCode.QUESTIONS_NOT_IMPORTED
    assert activity.status == ActivityStatus.PREPARING
    assert activity.version == 1
    assert fixture.publisher.published == []


def test_003_start_buzz_builds_board_and_publishes() -> None:
    """FR-001、FR-003；research R-37：`buzz.progress` 依組別各推播一次，不再送給全部學生。"""
    fixture = _Fixture()
    activity = fixture.add_activity()
    fixture.add_questions(activity)

    started = fixture.service.start_buzz(TEACHER)

    assert started is activity
    assert activity.status == ActivityStatus.IN_PROGRESS
    assert activity.started_at == NOW
    assert activity.version == 2
    board = fixture.boards.find_by_activity(activity.activity_id)
    assert board is not None
    assert board.version == 1
    assert [(q.number, q.kind, q.blank_labels) for q in board.questions] == [
        (1, QuestionKind.GROUP, [1, 2]),
        (2, QuestionKind.SINGLE, [None]),
    ]
    assert [(g.group_id, g.name) for g in board.groups] == [
        ("g1", "第一組"),
        ("g2", "第二組"),
        ("g3", "第三組"),
    ]
    assert fixture.publisher.published == [
        (
            ServerEvent(EventType.ACTIVITY_STATE_CHANGED, activity.to_state_payload()),
            Audience(activity_id=activity.activity_id),
        ),
        *(
            (
                ServerEvent(EventType.BUZZ_PROGRESS, board.to_progress_payload(group_id)),
                Audience(activity_id=activity.activity_id, role=Role.STUDENT, group_id=group_id),
            )
            for group_id in ("g1", "g2", "g3")
        ),
        (
            ServerEvent(EventType.BUZZ_BOARD, board.to_board_payload()),
            Audience(role=Role.TEACHER),
        ),
    ]


def test_003_end_buzz() -> None:
    fixture = _Fixture()
    activity = fixture.add_activity()
    fixture.add_questions(activity)
    fixture.service.start_buzz(TEACHER)
    fixture.publisher.published.clear()

    ended = fixture.service.end_buzz(TEACHER)

    assert ended is activity
    assert activity.status == ActivityStatus.ENDED
    assert activity.version == 3
    assert activity.results_available() is True
    assert fixture.publisher.published == [
        (
            ServerEvent(EventType.ACTIVITY_STATE_CHANGED, activity.to_state_payload()),
            Audience(activity_id=activity.activity_id),
        )
    ]
    # 作答總覽在結束後保留，供結果與 004 使用（FR-016）。
    assert fixture.boards.find_by_activity(activity.activity_id) is not None


@pytest.mark.parametrize("status", [ActivityStatus.PREPARING, ActivityStatus.ENDED])
def test_003_end_rejected_when_not_in_progress(status: ActivityStatus) -> None:
    fixture = _Fixture()
    activity = fixture.add_activity(status)
    with pytest.raises(DomainError) as caught:
        fixture.service.end_buzz(TEACHER)
    assert _code(caught) == ErrorCode.ACTIVITY_NOT_IN_PROGRESS
    assert activity.status == status
    assert activity.version == 1
    assert fixture.publisher.published == []


def test_003_end_without_activity() -> None:
    fixture = _Fixture()
    with pytest.raises(DomainError) as caught:
        fixture.service.end_buzz(TEACHER)
    assert _code(caught) == ErrorCode.NO_CURRENT_ACTIVITY


def test_003_start_and_end_require_teacher() -> None:
    """AC-011：服務層也檢查角色（憲章原則 IV）。"""
    fixture = _Fixture()
    activity = fixture.add_activity()
    fixture.add_questions(activity)
    for action in (fixture.service.start_buzz, fixture.service.end_buzz):
        with pytest.raises(DomainError) as caught:
            action(STUDENT)
        assert _code(caught) == ErrorCode.FORBIDDEN
    assert activity.status == ActivityStatus.PREPARING
    assert fixture.publisher.published == []


def test_003_start_and_end_are_synchronous() -> None:
    """research R-23：判定與寫入在同一個同步呼叫中完成。"""
    import inspect

    assert not inspect.iscoroutinefunction(ActivityService.start_buzz)
    assert not inspect.iscoroutinefunction(ActivityService.end_buzz)
