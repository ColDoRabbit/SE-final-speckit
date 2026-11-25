"""領域模型單元測試（FR-007、FR-010、FR-012、FR-015、FR-017）。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from quiz_app.domain.enums import ActivityStatus
from quiz_app.domain.models import Activity, Group, GroupRosterEntry, Participant

BASE_TIME = datetime(2026, 11, 24, 8, 0, 0, tzinfo=UTC)


def _activity(status: ActivityStatus = ActivityStatus.PREPARING) -> Activity:
    return Activity(
        activity_id="a1",
        join_code="042917",
        status=status,
        version=1,
        created_at=BASE_TIME,
        groups=[Group(group_id="g1", name="第一組"), Group(group_id="g2", name="Team A")],
    )


def _participant(
    token: str, group_id: str, nickname: str, joined_offset: int = 0, last_seen: float = 0.0
) -> Participant:
    return Participant(
        session_token=token,
        nickname=nickname,
        activity_id="a1",
        group_id=group_id,
        joined_at=BASE_TIME + timedelta(seconds=joined_offset),
        last_seen=last_seen,
        left_at=None,
    )


@pytest.mark.parametrize(
    ("status", "joinable", "locked"),
    [
        (ActivityStatus.PREPARING, True, False),
        (ActivityStatus.IN_PROGRESS, True, True),
        (ActivityStatus.ENDED, False, False),
    ],
)
def test_status_rules(status: ActivityStatus, joinable: bool, locked: bool) -> None:
    activity = _activity(status)
    assert activity.is_joinable() is joinable
    assert activity.is_group_locked() is locked


def test_end_sets_ended_and_bumps_version_once() -> None:
    activity = _activity()
    activity.end()
    assert activity.status is ActivityStatus.ENDED
    assert activity.version == 2
    activity.end()
    assert activity.version == 2


def test_to_state_payload() -> None:
    assert _activity().to_state_payload() == {
        "activity_id": "a1",
        "join_code": "042917",
        "status": "PREPARING",
        "version": 1,
        "results_available": False,  # 子功能 003 擴充
    }


def test_find_group_by_name_ignores_case_and_surrounding_spaces() -> None:
    activity = _activity()
    found = activity.find_group_by_name("  team a ")
    assert found is not None and found.group_id == "g2"
    assert activity.find_group_by_name("第九組") is None


def test_is_online_boundary_at_thirty_seconds() -> None:
    participant = _participant("t1", "g1", "小明", last_seen=100.0)
    assert participant.is_online(130.0, 30) is True
    assert participant.is_online(130.001, 30) is False


def test_left_participant_is_offline() -> None:
    participant = _participant("t1", "g1", "小明", last_seen=100.0)
    participant.left_at = BASE_TIME
    assert participant.is_online(100.0, 30) is False


def test_roster_lists_empty_groups_in_creation_order_and_sorts_nicknames() -> None:
    online = [
        _participant("t2", "g1", "小華", joined_offset=5),
        _participant("t1", "g1", "小明", joined_offset=1),
        _participant("t3", "g1", "小明", joined_offset=9),
    ]
    entries = GroupRosterEntry.from_activity(_activity(), online)
    assert [entry.name for entry in entries] == ["第一組", "Team A"]
    assert entries[0].online_count == 3
    assert entries[0].member_nicknames == ["小明", "小華", "小明"]
    assert entries[1].online_count == 0
    assert entries[1].member_nicknames == []
