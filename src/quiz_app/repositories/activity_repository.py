"""活動與組別儲存（FR-003、FR-004）。僅存在記憶體，伺服器重新啟動後清空。"""

from __future__ import annotations

from quiz_app.domain.enums import ActivityStatus
from quiz_app.domain.models import Activity


class ActivityRepository:
    """保存活動；同一時間最多一場未結束的活動由 ActivityService 維護。"""

    def __init__(self) -> None:
        self._activities: dict[str, Activity] = {}
        self._ids_by_join_code: dict[str, str] = {}
        self._used_join_codes: set[str] = set()

    def save_activity(self, activity: Activity) -> None:
        """新增或覆寫活動，並記錄其活動代碼。"""
        self._activities[activity.activity_id] = activity
        self._ids_by_join_code[activity.join_code] = activity.activity_id
        self._used_join_codes.add(activity.join_code)

    def find_activity_by_join_code(self, code: str) -> Activity | None:
        activity_id = self._ids_by_join_code.get(code)
        return self._activities.get(activity_id) if activity_id is not None else None

    def find_activity_by_id(self, activity_id: str) -> Activity | None:
        return self._activities.get(activity_id)

    def find_current_activity(self) -> Activity | None:
        """回傳唯一一個未結束的活動，沒有則回傳 None。"""
        for activity in self._activities.values():
            if activity.status != ActivityStatus.ENDED:
                return activity
        return None

    def find_latest_activity(self) -> Activity | None:
        """最後建立的一場活動（可能已結束），供老師在活動結束後看結果（003 FR-016）。

        以建立順序為準：覆寫既有活動不會改變它在字典中的位置。
        """
        return next(reversed(self._activities.values()), None)

    def used_join_codes(self) -> set[str]:
        """本次伺服器執行期間用過的所有活動代碼（回傳副本）。"""
        return set(self._used_join_codes)
