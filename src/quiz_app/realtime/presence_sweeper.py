"""背景逾時檢查（FR-012；AC-026）。

每秒呼叫 `MembershipService.expire_stale()`：學生關閉分頁或斷線超過 30 秒時，
最慢約 31 秒內推播 `roster.updated` 給老師（research R-04）。
"""

from __future__ import annotations

import asyncio
import logging

from quiz_app.services.membership_service import MembershipService

logger = logging.getLogger(__name__)


class PresenceSweeper:
    """在事件迴圈中定期檢查在線狀態；例外只記錄 log、不中止迴圈。"""

    INTERVAL_SECONDS: float = 1

    def __init__(self, membership_service: MembershipService) -> None:
        self._membership_service = membership_service

    async def run(self) -> None:
        """持續執行直到被取消（伺服器關閉時由 lifespan 取消）。"""
        while True:
            await asyncio.sleep(self.INTERVAL_SECONDS)
            try:
                self.sweep_once()
            except Exception:
                logger.exception("在線狀態檢查失敗，下一輪會再試一次")

    def sweep_once(self) -> None:
        self._membership_service.expire_stale()
