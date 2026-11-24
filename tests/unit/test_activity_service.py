"""ActivityService 建立活動單元測試（FR-003 ~ FR-005、FR-022；AC-005、AC-027、AC-029）。"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from datetime import UTC, datetime

import pytest

from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.models import Session
from quiz_app.realtime.events import Audience, EventType, ServerEvent
from quiz_app.repositories.activity_repository import ActivityRepository
from quiz_app.repositories.participant_registry import ParticipantRegistry
from quiz_app.services.activity_service import ActivityService
from quiz_app.services.input_validator import InputValidator
from quiz_app.services.membership_service import MembershipService

NOW = datetime(2026, 11, 24, 8, 0, tzinfo=UTC)
TEACHER = Session(token="t", role=Role.TEACHER, created_at=NOW)
GROUPS = ["第一組", "第二組", "第三組"]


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


def _sequence(values: list[int]) -> Callable[[int], int]:
    iterator: Iterator[int] = iter(values)
    return lambda upper: next(iterator)


def _service(
    random_below: Callable[[int], int] | None = None,
) -> tuple[ActivityService, ActivityRepository, FakePublisher]:
    repository = ActivityRepository()
    publisher = FakePublisher()
    validator = InputValidator()
    membership = MembershipService(
        repository, ParticipantRegistry(), validator, publisher, _Clock()
    )
    kwargs = {} if random_below is None else {"random_below": random_below}
    service = ActivityService(repository, validator, publisher, _Clock(), membership, **kwargs)
    return service, repository, publisher


def test_ac_005_creates_preparing_activity_with_groups() -> None:
    service, repository, publisher = _service()
    activity = service.create_activity(TEACHER, GROUPS, confirm_end_current=False)
    assert activity.status is ActivityStatus.PREPARING
    assert activity.version == 1
    assert [group.name for group in activity.groups] == GROUPS
    assert re.fullmatch(r"\d{6}", activity.join_code)
    assert repository.find_activity_by_id(activity.activity_id) is activity
    assert publisher.published == []


def test_group_names_are_stored_trimmed() -> None:
    service, _, _ = _service()
    activity = service.create_activity(TEACHER, [" 甲 ", "乙"], confirm_end_current=False)
    assert [group.name for group in activity.groups] == ["甲", "乙"]


def test_join_code_is_zero_padded() -> None:
    service, _, _ = _service(_sequence([42]))
    assert service.create_activity(TEACHER, GROUPS, False).join_code == "000042"


def test_join_code_collision_is_redrawn() -> None:
    service, repository, _ = _service(_sequence([123456, 123456, 654321]))
    first = service.create_activity(TEACHER, GROUPS, False)
    second = service.create_activity(TEACHER, GROUPS, True)
    assert first.join_code == "123456"
    assert second.join_code == "654321"
    assert repository.used_join_codes() == {"123456", "654321"}


def test_fifty_collisions_raise_internal_error_without_ending_old_activity() -> None:
    service, repository, publisher = _service(_sequence([111111] * 51))
    old = service.create_activity(TEACHER, GROUPS, False)
    with pytest.raises(DomainError) as excinfo:
        service.create_activity(TEACHER, GROUPS, True)
    assert excinfo.value.code is ErrorCode.INTERNAL_ERROR
    # 代碼在結束舊活動之前產生，失敗時不會留下「舊的已結束、新的沒建立」的狀態。
    assert old.status is ActivityStatus.PREPARING
    assert repository.find_current_activity() is old
    assert publisher.published == []


def test_ac_029_unconfirmed_create_is_rejected_and_old_activity_unchanged() -> None:
    service, repository, publisher = _service()
    old = service.create_activity(TEACHER, GROUPS, False)
    old.status = ActivityStatus.IN_PROGRESS
    with pytest.raises(DomainError) as excinfo:
        service.create_activity(TEACHER, ["甲", "乙"], confirm_end_current=False)
    assert excinfo.value.code is ErrorCode.CONFIRM_END_REQUIRED
    assert excinfo.value.http_status == 409
    assert old.status is ActivityStatus.IN_PROGRESS
    assert old.version == 1
    assert repository.find_current_activity() is old
    assert publisher.published == []


def test_ac_027_confirmed_create_ends_old_and_publishes_state_change() -> None:
    service, repository, publisher = _service()
    old = service.create_activity(TEACHER, GROUPS, False)
    new = service.create_activity(TEACHER, ["甲", "乙"], confirm_end_current=True)
    assert old.status is ActivityStatus.ENDED
    assert old.version == 2
    assert repository.find_current_activity() is new
    assert publisher.published == [
        (
            ServerEvent(type=EventType.ACTIVITY_STATE_CHANGED, payload=old.to_state_payload()),
            Audience(activity_id=old.activity_id),
        )
    ]


def test_invalid_groups_with_confirmation_do_not_end_old_activity() -> None:
    service, _, publisher = _service()
    old = service.create_activity(TEACHER, GROUPS, False)
    with pytest.raises(DomainError) as excinfo:
        service.create_activity(TEACHER, ["只有一組"], confirm_end_current=True)
    assert excinfo.value.code is ErrorCode.INVALID_GROUPS
    assert excinfo.value.details[0].field == "group_names"
    assert old.status is ActivityStatus.PREPARING
    assert publisher.published == []


def test_get_current_activity_none_then_present() -> None:
    service, _, _ = _service()
    assert service.get_current_activity(TEACHER) is None
    activity = service.create_activity(TEACHER, GROUPS, False)
    assert service.get_current_activity(TEACHER) is activity


def test_student_session_cannot_create_activity() -> None:
    service, _, _ = _service()
    student = Session(token="s", role=Role.STUDENT, created_at=NOW)
    with pytest.raises(DomainError) as excinfo:
        service.create_activity(student, GROUPS, False)
    assert excinfo.value.code is ErrorCode.FORBIDDEN
