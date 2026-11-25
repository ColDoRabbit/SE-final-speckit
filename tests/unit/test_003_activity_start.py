"""Activity 擴充的單元測試（FR-001、FR-004；data-model「001 實體的擴充」；tasks T005）。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from quiz_app.domain.enums import ActivityStatus
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.models import Activity, Group

CREATED = datetime(2026, 11, 25, 8, 0, 0, tzinfo=UTC)
STARTED = CREATED + timedelta(minutes=5)


def _activity(status: ActivityStatus = ActivityStatus.PREPARING) -> Activity:
    return Activity(
        activity_id="a1",
        join_code="042917",
        status=status,
        version=1,
        created_at=CREATED,
        groups=[Group("g1", "第一組"), Group("g2", "第二組")],
    )


def test_003_new_activity_has_not_started() -> None:
    activity = _activity()
    assert activity.started_at is None
    assert activity.results_available() is False


def test_003_start_moves_to_in_progress_and_records_server_time() -> None:
    activity = _activity()
    activity.start(STARTED)
    assert activity.status == ActivityStatus.IN_PROGRESS
    assert activity.started_at == STARTED
    assert activity.version == 2


@pytest.mark.parametrize(
    ("status", "phase"),
    [(ActivityStatus.IN_PROGRESS, "進行中"), (ActivityStatus.ENDED, "已結束")],
)
def test_003_start_rejected_outside_preparing(status: ActivityStatus, phase: str) -> None:
    """FR-001、AC-009：不在準備中時拒絕並說明目前的階段，活動不變。"""
    activity = _activity(status)
    with pytest.raises(DomainError) as caught:
        activity.start(STARTED)
    assert caught.value.code == ErrorCode.BUZZ_ALREADY_STARTED
    assert [d.message for d in caught.value.details] == [f"目前階段：{phase}"]
    assert activity.status == status
    assert activity.version == 1
    assert activity.started_at is None


def test_003_results_available_only_after_started_then_ended() -> None:
    """FR-004：準備中、進行中、準備中就結束都沒有結果；開始後才結束才有。"""
    preparing = _activity()
    assert preparing.results_available() is False

    in_progress = _activity()
    in_progress.start(STARTED)
    assert in_progress.results_available() is False

    ended_while_preparing = _activity()
    ended_while_preparing.end()
    assert ended_while_preparing.results_available() is False

    started_then_ended = _activity()
    started_then_ended.start(STARTED)
    started_then_ended.end()
    assert started_then_ended.status == ActivityStatus.ENDED
    assert started_then_ended.version == 3
    assert started_then_ended.results_available() is True


def test_003_state_payload_includes_results_available() -> None:
    activity = _activity()
    assert activity.to_state_payload()["results_available"] is False
    activity.start(STARTED)
    activity.end()
    assert activity.to_state_payload() == {
        "activity_id": "a1",
        "join_code": "042917",
        "status": "ENDED",
        "version": 3,
        "results_available": True,
    }
