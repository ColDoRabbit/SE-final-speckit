"""MembershipService 加入流程單元測試（FR-006 ~ FR-009、FR-015 ~ FR-017、FR-021）。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest

from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.models import Activity, Group, Session
from quiz_app.realtime.events import Audience, ServerEvent
from quiz_app.repositories.activity_repository import ActivityRepository
from quiz_app.repositories.participant_registry import ParticipantRegistry
from quiz_app.services.input_validator import InputValidator
from quiz_app.services.membership_service import MembershipService

T0 = datetime(2026, 11, 24, 8, 0, tzinfo=UTC)


class FakeClock:
    def __init__(self) -> None:
        self._now = T0
        self._mono = 100.0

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

    def publish(self, event: ServerEvent, audience: Audience) -> None:
        self.published.append((event, audience))


class Env:
    def __init__(self) -> None:
        self.clock = FakeClock()
        self.repository = ActivityRepository()
        self.registry = ParticipantRegistry()
        self.publisher = FakePublisher()
        self.service = MembershipService(
            self.repository, self.registry, InputValidator(), self.publisher, self.clock
        )

    def activity(
        self, status: ActivityStatus = ActivityStatus.PREPARING, code: str = "042917"
    ) -> Activity:
        activity = Activity(
            activity_id=str(uuid.uuid4()),
            join_code=code,
            status=status,
            version=1,
            created_at=T0,
            groups=[Group(group_id="g1", name="第一組"), Group(group_id="g2", name="第二組")],
        )
        self.repository.save_activity(activity)
        return activity


def student(token: str = "s1") -> Session:
    return Session(token=token, role=Role.STUDENT, created_at=T0)


@pytest.fixture
def env() -> Env:
    return Env()


def _code(excinfo: pytest.ExceptionInfo[DomainError]) -> ErrorCode:
    return excinfo.value.code


# ---- 7 步驟檢查順序（contracts/http-api.md）----


@pytest.mark.parametrize(
    ("join_code", "group_name", "nickname", "expected"),
    [
        ("12ab", "", "", ErrorCode.INVALID_JOIN_CODE),  # 1 格式優先於其他錯誤
        ("999999", "", "", ErrorCode.ACTIVITY_NOT_FOUND),  # 2
        ("042917", "   ", "", ErrorCode.GROUP_REQUIRED),  # 4 組別空白優先於暱稱
        ("042917", "第九組", "", ErrorCode.GROUP_NOT_FOUND),  # 5
        ("042917", "第一組", "  ", ErrorCode.INVALID_NICKNAME),  # 6
    ],
)
def test_check_order(
    env: Env, join_code: str, group_name: str, nickname: str, expected: ErrorCode
) -> None:
    env.activity()
    with pytest.raises(DomainError) as excinfo:
        env.service.join_group(student(), join_code, group_name, nickname)
    assert _code(excinfo) is expected


def test_ac_016_ended_activity_checked_before_group(env: Env) -> None:
    env.activity(ActivityStatus.ENDED)
    with pytest.raises(DomainError) as excinfo:
        env.service.join_group(student(), "042917", "", "")
    assert _code(excinfo) is ErrorCode.ACTIVITY_ENDED
    assert excinfo.value.message == "活動已結束，無法加入。"


def test_group_not_found_names_the_group_in_details(env: Env) -> None:
    env.activity()
    with pytest.raises(DomainError) as excinfo:
        env.service.join_group(student(), "042917", "第九組", "小明")
    assert excinfo.value.details[0].field == "group_name"
    assert "第九組" in excinfo.value.details[0].message


def test_ac_017_empty_nickname_details(env: Env) -> None:
    env.activity()
    with pytest.raises(DomainError) as excinfo:
        env.service.join_group(student(), "042917", "第一組", "")
    assert [(d.field, d.message) for d in excinfo.value.details] == [("nickname", "請輸入暱稱。")]


# ---- 正常加入與重新加入 ----


def test_ac_001_join_existing_group(env: Env) -> None:
    activity = env.activity()
    participant = env.service.join_group(student(), " 042917 ", " 第一組 ", " 小明 ")
    assert participant.activity_id == activity.activity_id
    assert participant.group_id == "g1"
    assert participant.nickname == "小明"
    assert participant.joined_at == T0
    assert participant.last_seen == 100.0
    assert env.service.get_participant(student()) is participant


def test_group_name_is_case_insensitive(env: Env) -> None:
    env.activity().groups.append(Group(group_id="g3", name="Team A"))
    assert env.service.join_group(student(), "042917", "team a", "x").group_id == "g3"


def test_fr_009_rejoin_same_group_updates_without_duplicate(env: Env) -> None:
    activity = env.activity()
    env.service.join_group(student(), "042917", "第一組", "小明")
    env.clock.advance(5)
    again = env.service.join_group(student(), "042917", "第一組", "阿明")
    assert len(env.registry.list_by_activity(activity.activity_id)) == 1
    assert again.nickname == "阿明"
    assert again.joined_at == T0 + timedelta(seconds=5)
    assert again.last_seen == 105.0


def test_ac_028_duplicate_nickname_allowed(env: Env) -> None:
    activity = env.activity()
    env.service.join_group(student("s1"), "042917", "第一組", "小明")
    env.service.join_group(student("s2"), "042917", "第一組", "小明")
    assert len(env.registry.list_by_activity(activity.activity_id)) == 2


def test_ac_019_switch_group_while_preparing(env: Env) -> None:
    env.activity()
    env.service.join_group(student(), "042917", "第一組", "小明")
    assert env.service.join_group(student(), "042917", "第二組", "小明").group_id == "g2"


def test_ac_015_join_in_progress_activity(env: Env) -> None:
    env.activity(ActivityStatus.IN_PROGRESS)
    assert env.service.join_group(student(), "042917", "第一組", "小明").group_id == "g1"


def test_ac_020_switch_group_while_in_progress_rejected(env: Env) -> None:
    activity = env.activity()
    env.service.join_group(student(), "042917", "第一組", "小明")
    activity.status = ActivityStatus.IN_PROGRESS
    with pytest.raises(DomainError) as excinfo:
        env.service.join_group(student(), "042917", "第二組", "小明")
    assert _code(excinfo) is ErrorCode.GROUP_LOCKED
    assert env.service.get_participant(student()).group_id == "g1"  # type: ignore[union-attr]


def test_fr_017_after_leaving_in_progress_only_original_group(env: Env) -> None:
    activity = env.activity()
    env.service.join_group(student(), "042917", "第一組", "小明")
    activity.status = ActivityStatus.IN_PROGRESS
    env.service.leave(student())
    with pytest.raises(DomainError) as excinfo:
        env.service.join_group(student(), "042917", "第二組", "小明")
    assert _code(excinfo) is ErrorCode.GROUP_LOCKED
    rejoined = env.service.join_group(student(), "042917", "第一組", "小明")
    assert rejoined.left_at is None


def test_joining_new_activity_after_old_one_ended(env: Env) -> None:
    old = env.activity(code="111111")
    env.service.join_group(student(), "111111", "第一組", "小明")
    old.end()
    new = env.activity(code="222222")
    participant = env.service.join_group(student(), "222222", "第二組", "小明")
    assert participant.activity_id == new.activity_id


def test_teacher_cannot_join(env: Env) -> None:
    env.activity()
    teacher = Session(token="t", role=Role.TEACHER, created_at=T0)
    with pytest.raises(DomainError) as excinfo:
        env.service.join_group(teacher, "042917", "第一組", "x")
    assert _code(excinfo) is ErrorCode.FORBIDDEN


# ---- 離開與 heartbeat ----


def test_fr_021_leave_sets_left_at_and_is_idempotent(env: Env) -> None:
    env.activity()
    env.service.leave(student())  # 尚未加入：不動作
    env.service.join_group(student(), "042917", "第一組", "小明")
    env.service.leave(student())
    first_left_at = env.service.get_participant(student()).left_at  # type: ignore[union-attr]
    env.clock.advance(3)
    env.service.leave(student())
    assert first_left_at == T0
    assert env.service.get_participant(student()).left_at == first_left_at  # type: ignore[union-attr]


def test_heartbeat_updates_last_seen_and_returns_status(env: Env) -> None:
    env.activity()
    assert env.service.heartbeat(student()) is None
    env.service.join_group(student(), "042917", "第一組", "小明")
    env.clock.advance(12)
    assert env.service.heartbeat(student()) is ActivityStatus.PREPARING
    assert env.service.get_participant(student()).last_seen == 112.0  # type: ignore[union-attr]


def test_heartbeat_after_leaving_does_not_revive(env: Env) -> None:
    env.activity()
    env.service.join_group(student(), "042917", "第一組", "小明")
    env.service.leave(student())
    env.clock.advance(5)
    env.service.heartbeat(student())
    participant = env.service.get_participant(student())
    assert participant is not None and participant.last_seen == 100.0


def test_get_joinable_activity(env: Env) -> None:
    activity = env.activity()
    assert env.service.get_joinable_activity("042917") is activity
    with pytest.raises(DomainError) as excinfo:
        env.service.get_joinable_activity("abc")
    assert _code(excinfo) is ErrorCode.INVALID_JOIN_CODE
