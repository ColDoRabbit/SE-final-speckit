"""儲存單元測試（FR-016、FR-018；data-model；tasks T008）。"""

from __future__ import annotations

from datetime import UTC, datetime

from quiz_app.domain.buzz import BuzzBoard, BuzzGroup, BuzzQuestion
from quiz_app.domain.enums import ActivityStatus
from quiz_app.domain.models import Activity
from quiz_app.domain.questions import QuestionKind
from quiz_app.repositories.activity_repository import ActivityRepository
from quiz_app.repositories.buzz_repository import BuzzRepository

NOW = datetime(2026, 11, 25, 8, 0, 0, tzinfo=UTC)


def _board(activity_id: str) -> BuzzBoard:
    return BuzzBoard(
        activity_id=activity_id,
        questions=[BuzzQuestion(1, QuestionKind.SINGLE, [None])],
        groups=[BuzzGroup("g1", "第一組"), BuzzGroup("g2", "第二組")],
    )


def _activity(activity_id: str, code: str, status: ActivityStatus) -> Activity:
    return Activity(activity_id, code, status, 1, NOW)


def test_003_buzz_repository_keeps_boards_per_activity() -> None:
    """FR-018：不同活動的作答總覽互不影響；未開始搶答的活動沒有總覽。"""
    repository = BuzzRepository()
    first, second = _board("a1"), _board("a2")
    repository.save(first)
    repository.save(second)
    assert repository.find_by_activity("a1") is first
    assert repository.find_by_activity("a2") is second
    assert repository.find_by_activity("a3") is None


def test_003_find_latest_activity_includes_ended() -> None:
    """FR-016：活動結束後老師仍能取得最近一場活動。"""
    repository = ActivityRepository()
    assert repository.find_latest_activity() is None

    older = _activity("a1", "100001", ActivityStatus.ENDED)
    repository.save_activity(older)
    assert repository.find_latest_activity() is older

    newer = _activity("a2", "100002", ActivityStatus.PREPARING)
    repository.save_activity(newer)
    assert repository.find_latest_activity() is newer

    newer.status = ActivityStatus.ENDED
    repository.save_activity(newer)  # 覆寫同一場活動不改變先後
    assert repository.find_latest_activity() is newer
    assert repository.find_current_activity() is None
