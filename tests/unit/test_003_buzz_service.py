"""BuzzService 送出與作答表的單元測試（FR-005 ~ FR-011、FR-013；AC-014；tasks T023）。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from quiz_app.domain.buzz import BlankAnswer, BuzzBoard, BuzzGroup, BuzzQuestion
from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.models import Activity, Group, Participant, Session
from quiz_app.domain.questions import QuestionKind
from quiz_app.realtime.events import Audience, EventType, ServerEvent
from quiz_app.repositories.activity_repository import ActivityRepository
from quiz_app.repositories.buzz_repository import BuzzRepository
from quiz_app.repositories.participant_registry import ParticipantRegistry
from quiz_app.services.buzz_service import BuzzService
from quiz_app.services.input_validator import InputValidator
from quiz_app.services.membership_service import MembershipService

START = datetime(2026, 11, 25, 8, 0, tzinfo=UTC)
GROUPS = [Group("g1", "第一組"), Group("g2", "第二組")]


class _Clock:
    def __init__(self) -> None:
        self.current = START

    def now(self) -> datetime:
        return self.current

    def monotonic(self) -> float:
        return 0.0


class FakePublisher:
    def __init__(self) -> None:
        self.published: list[tuple[ServerEvent, Audience]] = []

    def publish(self, event: ServerEvent, audience: Audience) -> None:
        self.published.append((event, audience))


class _Fixture:
    def __init__(self, status: ActivityStatus = ActivityStatus.IN_PROGRESS) -> None:
        self.clock = _Clock()
        self.activities = ActivityRepository()
        self.participants = ParticipantRegistry()
        self.boards = BuzzRepository()
        self.publisher = FakePublisher()
        validator = InputValidator()
        membership = MembershipService(
            self.activities, self.participants, validator, self.publisher, self.clock
        )
        self.service = BuzzService(
            membership, self.activities, self.boards, validator, self.clock, self.publisher
        )
        self.activity = Activity("a1", "100001", ActivityStatus.PREPARING, 1, START, list(GROUPS))
        self.activities.save_activity(self.activity)
        if status is not ActivityStatus.PREPARING:
            self.activity.start(START)
            self.boards.save(
                BuzzBoard(
                    "a1",
                    [
                        BuzzQuestion(1, QuestionKind.GROUP, [1, 2]),
                        BuzzQuestion(2, QuestionKind.SINGLE, [None]),
                    ],
                    [BuzzGroup(g.group_id, g.name) for g in GROUPS],
                )
            )
        if status is ActivityStatus.ENDED:
            self.activity.end()

    def student(self, token: str, group_id: str, nickname: str = "小明") -> Session:
        self.participants.save(Participant(token, nickname, "a1", group_id, START, last_seen=0.0))
        return Session(token, Role.STUDENT, START)

    @property
    def board(self) -> BuzzBoard:
        board = self.boards.find_by_activity("a1")
        assert board is not None
        return board


def _rejected(action: object, code: ErrorCode) -> DomainError:
    assert callable(action)
    with pytest.raises(DomainError) as caught:
        action()
    assert caught.value.code == code
    return caught.value


def test_003_submit_success_records_server_time_and_publishes() -> None:
    fixture = _Fixture()
    student = fixture.student("s1", "g1", "小明")
    fixture.clock.current = START + timedelta(seconds=42)

    saved = fixture.service.submit(student, 1, [" 葉綠體 ", "二氧化碳"])

    assert saved.received_at == START + timedelta(seconds=42)
    assert saved.sequence == 1
    assert (saved.group_id, saved.group_name, saved.nickname) == ("g1", "第一組", "小明")
    assert saved.answers == [BlankAnswer(1, "葉綠體"), BlankAnswer(2, "二氧化碳")]
    assert fixture.board.winner_of(1) is saved
    assert fixture.publisher.published == [
        (
            ServerEvent(EventType.BUZZ_PROGRESS, fixture.board.to_progress_payload("g1")),
            Audience(activity_id="a1", role=Role.STUDENT, group_id="g1"),
        ),
        (
            ServerEvent(EventType.BUZZ_BOARD, fixture.board.to_board_payload()),
            Audience(role=Role.TEACHER),
        ),
    ]


def test_003_sequence_increases_with_each_win() -> None:
    fixture = _Fixture()
    first = fixture.service.submit(fixture.student("s1", "g1"), 2, ["甲"])
    second = fixture.service.submit(fixture.student("s2", "g2"), 1, ["乙", "丙"])
    assert (first.sequence, second.sequence) == (1, 2)


def test_003_not_in_group() -> None:
    """AC-014：未加入或已離開的學生。"""
    fixture = _Fixture()
    stranger = Session("x", Role.STUDENT, START)
    _rejected(lambda: fixture.service.submit(stranger, 2, ["a"]), ErrorCode.NOT_IN_GROUP)

    left = fixture.student("s1", "g1")
    participant = fixture.participants.find_by_session("s1")
    assert participant is not None
    participant.left_at = START
    _rejected(lambda: fixture.service.submit(left, 2, ["a"]), ErrorCode.NOT_IN_GROUP)
    _rejected(lambda: fixture.service.get_sheet(left), ErrorCode.NOT_IN_GROUP)


def test_003_buzz_not_started_and_ended() -> None:
    preparing = _Fixture(ActivityStatus.PREPARING)
    student = preparing.student("s1", "g1")
    _rejected(lambda: preparing.service.submit(student, 1, ["a", "b"]), ErrorCode.BUZZ_NOT_STARTED)
    _rejected(lambda: preparing.service.get_sheet(student), ErrorCode.BUZZ_NOT_STARTED)

    ended = _Fixture(ActivityStatus.ENDED)
    late = ended.student("s1", "g1")
    _rejected(lambda: ended.service.submit(late, 2, ["a"]), ErrorCode.BUZZ_ENDED)
    assert ended.board.winner_of(2) is None


def test_003_question_not_found_and_validation_errors_pass_through() -> None:
    fixture = _Fixture()
    student = fixture.student("s1", "g1")
    _rejected(lambda: fixture.service.submit(student, 9, ["a"]), ErrorCode.QUESTION_NOT_FOUND)
    error = _rejected(
        lambda: fixture.service.submit(student, 1, ["a"]), ErrorCode.INCOMPLETE_ANSWER
    )
    assert [d.message for d in error.details] == ["（2）尚未填寫"]
    _rejected(lambda: fixture.service.submit(student, 2, ["字" * 201]), ErrorCode.INVALID_ANSWER)


def test_003_already_submitted_by_own_group() -> None:
    """FR-009：同組再送被拒，不保存、不推播。"""
    fixture = _Fixture()
    fixture.service.submit(fixture.student("s1", "g1"), 2, ["第一次"])
    fixture.publisher.published.clear()
    error = _rejected(
        lambda: fixture.service.submit(fixture.student("s2", "g1", "小華"), 2, ["第二次"]),
        ErrorCode.ALREADY_SUBMITTED,
    )
    assert error.details == []
    assert fixture.publisher.published == []


def test_003_other_group_can_submit_a_won_question() -> None:
    """FR-010、FR-011、AC-029（research R-37）：其他組照常保存，只推播給送出者的組別與老師。"""
    fixture = _Fixture()
    first = fixture.service.submit(fixture.student("s1", "g1"), 2, ["第一組"])
    fixture.publisher.published.clear()

    second = fixture.service.submit(fixture.student("s3", "g2"), 2, ["第二組"])

    assert fixture.board.winner_of(2) is first
    assert fixture.board.submissions_of(2) == [first, second]
    assert [audience for _, audience in fixture.publisher.published] == [
        Audience(activity_id="a1", role=Role.STUDENT, group_id="g2"),
        Audience(role=Role.TEACHER),
    ]
    assert fixture.board.group_version("g1") == 2
    assert fixture.board.group_version("g2") == 2


def test_003_errors_record_nothing_and_publish_nothing() -> None:
    fixture = _Fixture()
    student = fixture.student("s1", "g1")
    for number, answers in [(9, ["a"]), (1, ["a"]), (2, [" "]), (2, ["字" * 201])]:
        with pytest.raises(DomainError):
            fixture.service.submit(student, number, answers)
    assert fixture.board.version == 1
    assert all(result.winner is None for result in fixture.board.results())
    assert fixture.publisher.published == []


def test_003_teacher_cannot_submit_or_read_sheet() -> None:
    fixture = _Fixture()
    teacher = Session("t", Role.TEACHER, START)
    _rejected(lambda: fixture.service.submit(teacher, 2, ["a"]), ErrorCode.FORBIDDEN)
    _rejected(lambda: fixture.service.get_sheet(teacher), ErrorCode.FORBIDDEN)


def test_003_get_sheet_has_own_group_and_no_answers() -> None:
    """FR-013：作答表含本組名稱與各題狀態，不含任何答案（包括本組）。"""
    fixture = _Fixture()
    student = fixture.student("s1", "g1")
    fixture.service.submit(student, 2, ["MARKER-OWN"])
    fixture.service.submit(fixture.student("s2", "g2"), 1, ["MARKER-A", "MARKER-B"])

    sheet = fixture.service.get_sheet(student)

    assert sheet == {
        "activity_id": "a1",
        "version": 2,
        "status": "IN_PROGRESS",
        "own_group_name": "第一組",
        "questions": [
            {"number": 1, "blank_labels": [1, 2], "submitted": False},
            {"number": 2, "blank_labels": [None], "submitted": True},
        ],
    }
    assert "MARKER" not in repr(sheet)
    assert "第二組" not in repr(sheet)


def test_003_progress_events_only_contain_own_group() -> None:
    """FR-003、FR-013（research R-37）：學生的連線快照只有自己組別的作答狀況。"""
    fixture = _Fixture()
    student = fixture.student("s1", "g1")
    fixture.service.submit(fixture.student("s2", "g2"), 2, ["別組"])

    events = fixture.service.progress_events(student)

    assert events == [ServerEvent(EventType.BUZZ_PROGRESS, fixture.board.to_progress_payload("g1"))]
    teacher_events = fixture.service.progress_events(Session("t", Role.TEACHER, START))
    assert teacher_events == [ServerEvent(EventType.BUZZ_BOARD, fixture.board.to_board_payload())]


def test_003_get_sheet_after_end() -> None:
    fixture = _Fixture(ActivityStatus.ENDED)
    sheet = fixture.service.get_sheet(fixture.student("s1", "g2"))
    assert sheet["status"] == "ENDED"
    assert sheet["own_group_name"] == "第二組"
