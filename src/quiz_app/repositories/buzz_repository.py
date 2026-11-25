"""各活動的作答總覽（FR-016、FR-018；僅記憶體，伺服器重新啟動即清空）。"""

from __future__ import annotations

from quiz_app.domain.buzz import BuzzBoard


class BuzzRepository:
    """以 activity_id 為鍵保存 `BuzzBoard`；新活動自然沒有作答紀錄（FR-018）。"""

    def __init__(self) -> None:
        self._boards: dict[str, BuzzBoard] = {}

    def save(self, board: BuzzBoard) -> None:
        """開始搶答時保存；同一活動只會開始一次（ActivityService 檢查階段）。"""
        self._boards[board.activity_id] = board

    def find_by_activity(self, activity_id: str) -> BuzzBoard | None:
        """該活動的作答總覽；活動結束後仍可取得（供結果與 004）；未開始搶答時為 None。"""
        return self._boards.get(activity_id)
