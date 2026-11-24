"""領域列舉（FR-001、FR-015）。"""

from __future__ import annotations

from enum import StrEnum


class Role(StrEnum):
    """使用者角色。"""

    TEACHER = "TEACHER"
    STUDENT = "STUDENT"


class ActivityStatus(StrEnum):
    """活動狀態。"""

    PREPARING = "PREPARING"
    IN_PROGRESS = "IN_PROGRESS"
    ENDED = "ENDED"
