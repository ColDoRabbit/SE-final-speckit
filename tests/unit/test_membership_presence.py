"""在線判定與 roster 推播單元測試（FR-011、FR-012；AC-014、AC-026）。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.models import Activity, Group, Session
from quiz_app.realtime.events import Audience, EventType, ServerEvent
from quiz_app.repositories.activity_repository import ActivityRepository
from quiz_app.repositories.participant_registry import ParticipantRegistry
from quiz_app.services.input_validator import InputValidator
from quiz_app.services.membership_service import MembershipService

T0 = datetime(2026, 11, 24, 8, 0, tzinfo=UTC)


class FakeClock:
    def __init__(self) -> None:
        self._now, self._mono = T0, 100.0

    def now(self) -> datetime:
        return self._now

    def monotonic(self) -> float:
        return self._mono

    def advance(self, seconds: float) -> None:
        self._now += timedelta(seconds=seconds)
        self._mono += seconds


class FakePublisher:
    def __init__(self) -> None:
        self.published: list[tuple[ServerEvent, Audience]] = []

    def rosters(self) -> list[tuple[dict[str, object], Audience]]:
        return [(e.payload, a) for e, a in self.published if e.type is EventType.ROSTER_UPDATED]


def student(token: str) -> Session:
    return Session(token=token, role=Role.STUDENT, created_at=T0)


class Env:
    def __init__(self) -> None:
        self.clock = FakeClock()
        self.repository = ActivityRepository()
        self.publisher = FakePublisher()
        self.publisher.publish = lambda e, a: self.publisher.published.append((e, a))  # type: ignore[method-assign]
        self.service = MembershipService(
            self.repository, ParticipantRegistry(), InputValidator(), self.publisher, self.clock
        )
        self.activity = Activity(
            activity_id="act",
            join_code="042917",
            status=ActivityStatus.PREPARING,
            version=1,
            created_at=T0,
            groups=[Group(group_id="g1", name="第一組"), Group(group_id="g2", name="第二組")],
        )
        self.repository.save_activity(self.activity)

    def join(self, token: str, group: str = "第一組", nickname: str = "小明") -> None:
        self.service.join_group(student(token), "042917", group, nickname)


@pytest.fixture
def env() -> Env:
    return Env()


def _counts(payload: dict[str, object]) -> dict[str, int]:
    groups = payload["groups"]
    assert isinstance(groups, list)
    return {group["name"]: group["online_count"] for group in groups}


def test_list_online_members_excludes_left_and_stale(env: Env) -> None:
    env.join("s1")
    env.join("s2")
    env.join("s3", group="第二組")
    env.service.leave(student("s2"))
    online = env.service.list_online_members("act")
    assert [p.session_token for p in online["g1"]] == ["s1"]
    assert [p.session_token for p in online["g2"]] == ["s3"]


def test_thirty_second_boundary(env: Env) -> None:
    env.join("s1")
    env.clock.advance(30.0)
    assert len(env.service.list_online_members("act").get("g1", [])) == 1
    env.clock.advance(0.001)
    assert env.service.list_online_members("act").get("g1", []) == []


def test_join_and_leave_publish_roster_to_teachers(env: Env) -> None:
    env.join("s1")
    env.join("s2")
    env.service.leave(student("s1"))
    rosters = env.publisher.rosters()
    assert [_counts(payload)["第一組"] for payload, _ in rosters] == [1, 2, 1]
    assert all(
        audience == Audience(activity_id="act", role=Role.TEACHER) for _, audience in rosters
    )
    assert rosters[-1][0]["activity_id"] == "act"


def test_repeated_leave_does_not_republish(env: Env) -> None:
    env.join("s1")
    env.service.leave(student("s1"))
    before = len(env.publisher.rosters())
    env.service.leave(student("s1"))
    assert len(env.publisher.rosters()) == before


def test_expire_stale_publishes_once_per_changed_activity(env: Env) -> None:
    env.join("s1")
    env.join("s2")
    env.clock.advance(20)
    env.service.heartbeat(student("s2"))
    before = len(env.publisher.rosters())

    assert env.service.expire_stale() == set()  # 尚無人逾時
    assert len(env.publisher.rosters()) == before

    env.clock.advance(11)  # s1 已 31 秒未連繫，s2 只有 11 秒
    assert env.service.expire_stale() == {"act"}
    rosters = env.publisher.rosters()
    assert len(rosters) == before + 1
    assert _counts(rosters[-1][0]) == {"第一組": 1, "第二組": 0}

    assert env.service.expire_stale() == set()  # 沒有新變化就不再推播
    assert len(env.publisher.rosters()) == before + 1


def test_fr_022_ended_activity_members_are_not_online(env: Env) -> None:
    env.join("s1")
    env.join("s2", group="第二組")
    env.activity.end()
    env.service.heartbeat(student("s1"))  # 學生分頁的 heartbeat 仍會持續送達
    assert env.service.list_online_members("act") == {}

    assert env.service.expire_stale() == {"act"}  # 人數由 1/1 變為 0/0，推播一次
    assert _counts(env.publisher.rosters()[-1][0]) == {"第一組": 0, "第二組": 0}
    assert env.service.expire_stale() == set()


def test_rejoin_after_timeout_counts_again(env: Env) -> None:
    env.join("s1")
    env.clock.advance(31)
    env.service.expire_stale()
    env.join("s1")
    assert _counts(env.publisher.rosters()[-1][0])["第一組"] == 1
