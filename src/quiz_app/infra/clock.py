"""伺服器時間來源（憲章原則 IV；research R-05）。

所有時間判定都經由 `Clock` 取得，測試時可注入假時鐘。
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from typing import Protocol


class Clock(Protocol):
    """伺服器時間介面。"""

    def now(self) -> datetime:
        """回傳帶時區（UTC）的目前時間，供顯示與紀錄使用。"""
        ...

    def monotonic(self) -> float:
        """回傳單調遞增秒數，供逾時判定使用（不受系統時間調整影響）。"""
        ...


class SystemClock:
    """以系統時間實作的 `Clock`。"""

    def now(self) -> datetime:
        return datetime.now(UTC)

    def monotonic(self) -> float:
        return time.monotonic()
