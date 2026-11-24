"""ActivityService.get_roster 單元測試（FR-010、FR-011；AC-013、AC-018、AC-028）。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from quiz_app.domain.enums import Role
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.models import Session
from quiz_app.realtime.events import Audience, ServerEvent
from quiz_app.repositories.activity_repository import ActivityRepository
from quiz_app.repositories.participant_registry import ParticipantRegistry
from quiz_app.services.activity_service import ActivityService
from quiz_app.services.input_validator import InputValidator
from quiz_app.services.membership_service import MembershipService

T0 = datetime(2026, 11, 24, 8, 0, tzinfo=UTC)
TEACHER = Session(token="t", role=Role.TEACHER, created_at=T0)


class FakeClock:
    def __init__(self) -> None:
        self._now, self._mono = T0, 0.0

    def now(self) -> datetime:
        return self._now

    def monotonic(self) -> float:
        return self._mono

    def advance(self, seconds: float) -> None:
        self._now += timedelta(seconds=seconds)
        self._mono += seconds


class NullPublisher:
    def publish(self, event: ServerEvent, audience: Audience) -> None:
        pass


@pytest.fixture
def setup() -> tuple[ActivityService, MembershipService, FakeClock]:
    clock = FakeClock()
    repository = ActivityRepository()
    validator = InputValidator()
    publisher = NullPublisher()
    membership = MembershipService(repository, ParticipantRegistry(), validator, publisher, clock)
    activities = ActivityService(repository, validator, publisher, clock, membership)
    return activities, membership, clock


def test_roster_lists_zero_member_groups_in_creation_order(
    setup: tuple[ActivityService, MembershipService, FakeClock],
) -> None:
    activities, _, _ = setup
    activity = activities.create_activity(TEACHER, ["丙組", "甲組", "乙組"], False)
    roster = activities.get_roster(TEACHER, activity.activity_id)
    assert [(e.name, e.online_count, e.member_nicknames) for e in roster] == [
        ("丙組", 0, []),
        ("甲組", 0, []),
        ("乙組", 0, []),
    ]


def test_nicknames_sorted_by_join_time_and_duplicates_kept(
    setup: tuple[ActivityService, MembershipService, FakeClock],
) -> None:
    activities, membership, clock = setup
    activity = activities.create_activity(TEACHER, ["甲組", "乙組"], False)
    for token, nickname in [("s1", "小華"), ("s2", "小明"), ("s3", "小華")]:
        student = Session(token=token, role=Role.STUDENT, created_at=T0)
        membership.join_group(student, activity.join_code, "甲組", nickname)
        clock.advance(1)
    roster = activities.get_roster(TEACHER, activity.activity_id)
    assert roster[0].online_count == 3
    assert roster[0].member_nicknames == ["小華", "小明", "小華"]
    assert roster[0].to_payload() == {
        "group_id": roster[0].group_id,
        "name": "甲組",
        "online_count": 3,
        "member_nicknames": ["小華", "小明", "小華"],
    }


def test_unknown_activity_is_not_found(
    setup: tuple[ActivityService, MembershipService, FakeClock],
) -> None:
    activities, _, _ = setup
    with pytest.raises(DomainError) as excinfo:
        activities.get_roster(TEACHER, "no-such-activity")
    assert excinfo.value.code is ErrorCode.ACTIVITY_NOT_FOUND
    assert excinfo.value.http_status == 404
