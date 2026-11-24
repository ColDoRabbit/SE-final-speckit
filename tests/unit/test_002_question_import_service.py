"""QuestionImportService 單元測試（FR-001、FR-002、FR-014、FR-016；AC-006、AC-008、AC-011、AC-015、
AC-016、AC-023）。使用假 gateway 與真實 repository，不連線 Google。
"""

from __future__ import annotations

import asyncio
import uuid
from datetime import UTC, datetime

import pytest
from support.fake_guided_notes_gateway import DEFAULT_EMAIL, FakeGuidedNotesGateway
from support.guided_notes_builder import build_guided_notes, single

from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.models import Activity, Group, Session
from quiz_app.domain.questions import QuestionSet
from quiz_app.repositories.activity_repository import ActivityRepository
from quiz_app.repositories.question_repository import QuestionRepository
from quiz_app.services.guided_notes_parser import GuidedNotesParser
from quiz_app.services.question_import_service import QuestionImportService

NOW = datetime(2026, 11, 24, 8, 30, tzinfo=UTC)
SHEET_URL = (
    "https://docs.google.com/spreadsheets/d/1FakeSpreadsheetId0123456789abcdefghijklmnop/edit"
)
TEACHER = Session(token="t", role=Role.TEACHER, created_at=NOW)


class _Clock:
    def now(self) -> datetime:
        return NOW

    def monotonic(self) -> float:
        return 0.0


class _Fixture:
    def __init__(self, question_count: int = 6) -> None:
        self.activities = ActivityRepository()
        self.questions = QuestionRepository()
        grid = build_guided_notes([single(n) for n in range(1, question_count + 1)]).grid
        self.gateway = FakeGuidedNotesGateway.with_grid(grid)
        self.service = QuestionImportService(
            self.activities, self.gateway, GuidedNotesParser(), self.questions, _Clock()
        )

    def seed(self, status: ActivityStatus = ActivityStatus.PREPARING) -> Activity:
        activity = Activity(
            activity_id=str(uuid.uuid4()),
            join_code=f"{len(self.activities.used_join_codes()) + 100000:06d}",
            status=status,
            version=1,
            created_at=NOW,
            groups=[Group(group_id="g", name="第一組")],
        )
        self.activities.save_activity(activity)
        return activity

    def run(self, url: str = SHEET_URL, session: Session = TEACHER) -> QuestionSet:
        return asyncio.run(self.service.import_questions(session, url))

    def error(self, url: str = SHEET_URL, session: Session = TEACHER) -> DomainError:
        with pytest.raises(DomainError) as caught:
            self.run(url, session)
        return caught.value


def test_002_ac_015_no_activity_rejected_without_fetch() -> None:
    fixture = _Fixture()
    assert fixture.error().code is ErrorCode.NO_CURRENT_ACTIVITY
    assert fixture.gateway.fetch_count == 0


def test_002_ac_006_in_progress_rejected_without_fetch() -> None:
    fixture = _Fixture()
    fixture.seed(ActivityStatus.IN_PROGRESS)
    assert fixture.error().code is ErrorCode.ACTIVITY_NOT_PREPARING
    assert fixture.gateway.fetch_count == 0


def test_invalid_url_rejected_without_fetch() -> None:
    fixture = _Fixture()
    fixture.seed()
    assert fixture.error("https://example.com").code is ErrorCode.INVALID_SHEET_URL
    assert fixture.gateway.fetch_count == 0


def test_student_session_is_forbidden() -> None:
    fixture = _Fixture()
    fixture.seed()
    student = Session(token="s", role=Role.STUDENT, created_at=NOW)
    assert fixture.error(session=student).code is ErrorCode.FORBIDDEN
    assert fixture.gateway.fetch_count == 0


def test_success_saves_question_set() -> None:
    fixture = _Fixture()
    activity = fixture.seed()
    question_set = fixture.run()
    assert question_set.activity_id == activity.activity_id
    assert [q.number for q in question_set.questions] == [1, 2, 3, 4, 5, 6]
    assert question_set.imported_at == NOW
    assert question_set.source.url == SHEET_URL
    assert question_set.writable is True
    assert question_set.service_account_email is None
    assert fixture.questions.find_by_activity(activity.activity_id) is question_set


def test_002_ac_008_reimport_replaces_whole_set() -> None:
    fixture = _Fixture()
    activity = fixture.seed()
    fixture.run()
    fixture.gateway.use_grid(build_guided_notes([single(n) for n in range(1, 5)]).grid)
    fixture.run()
    stored = fixture.questions.find_by_activity(activity.activity_id)
    assert stored is not None and [q.number for q in stored.questions] == [1, 2, 3, 4]


@pytest.mark.parametrize(
    "code",
    [
        ErrorCode.SHEET_NOT_FOUND,
        ErrorCode.SHEET_ACCESS_DENIED,
        ErrorCode.SHEET_UNAVAILABLE,
        ErrorCode.GOOGLE_NOT_CONFIGURED,
        ErrorCode.WORKSHEET_NOT_FOUND,
    ],
)
def test_gateway_errors_keep_previous_set(code: ErrorCode) -> None:
    fixture = _Fixture()
    activity = fixture.seed()
    previous = fixture.run()
    fixture.gateway.fail_with = code
    assert fixture.error().code is code
    assert fixture.questions.find_by_activity(activity.activity_id) is previous


def test_002_ac_011_format_error_keeps_previous_set() -> None:
    fixture = _Fixture()
    activity = fixture.seed()
    previous = fixture.run()
    fixture.gateway.use_grid(
        build_guided_notes([single(1)], header_titles=("題號", "題目", "答案")).grid
    )
    assert fixture.error().code is ErrorCode.HEADER_NOT_FOUND
    assert fixture.questions.find_by_activity(activity.activity_id) is previous


def test_002_ac_023_activity_ended_during_fetch() -> None:
    fixture = _Fixture()
    activity = fixture.seed()
    fixture.gateway.on_fetch = activity.end
    assert fixture.error().code is ErrorCode.ACTIVITY_CHANGED
    assert fixture.questions.find_by_activity(activity.activity_id) is None


def test_new_activity_created_during_fetch() -> None:
    fixture = _Fixture()
    activity = fixture.seed()

    def replace_activity() -> None:
        activity.end()
        fixture.seed()

    fixture.gateway.on_fetch = replace_activity
    assert fixture.error().code is ErrorCode.ACTIVITY_CHANGED
    assert fixture.questions.find_by_activity(activity.activity_id) is None


def test_002_ac_016_view_only_records_service_account() -> None:
    fixture = _Fixture()
    fixture.seed()
    fixture.gateway.writable = False
    question_set = fixture.run()
    assert question_set.writable is False
    assert question_set.service_account_email == DEFAULT_EMAIL


# ---------- get_question_set（US-02；FR-019） ----------


def test_get_question_set_without_activity_is_none() -> None:
    assert _Fixture().service.get_question_set(TEACHER) is None


def test_get_question_set_returns_current_activity_set() -> None:
    fixture = _Fixture()
    fixture.seed()
    imported = fixture.run()
    assert fixture.service.get_question_set(TEACHER) is imported


def test_get_question_set_in_progress_activity() -> None:
    fixture = _Fixture()
    activity = fixture.seed()
    imported = fixture.run()
    activity.status = ActivityStatus.IN_PROGRESS
    assert fixture.service.get_question_set(TEACHER) is imported


def test_get_question_set_for_new_activity_is_none() -> None:
    fixture = _Fixture()
    activity = fixture.seed()
    fixture.run()
    activity.end()
    fixture.seed()
    assert fixture.service.get_question_set(TEACHER) is None


def test_get_question_set_rejects_student() -> None:
    fixture = _Fixture()
    student = Session(token="s", role=Role.STUDENT, created_at=NOW)
    with pytest.raises(DomainError) as caught:
        fixture.service.get_question_set(student)
    assert caught.value.code is ErrorCode.FORBIDDEN
