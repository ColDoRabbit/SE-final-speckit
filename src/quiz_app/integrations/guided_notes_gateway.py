"""GuidedNotesGateway：以介面隔離 Google 試算表（FR-005、FR-006；research R-14）。

服務與解析只依賴這個介面與 domain 物件；測試以 `tests/support/fake_guided_notes_gateway.py`
的假 gateway 取代，不連線 Google、不使用真實憑證（憲章原則 III）。
"""

from __future__ import annotations

from typing import Protocol

from quiz_app.domain.questions import CellWrite, SheetSource, SheetUrl, WorksheetSnapshot


class GuidedNotesGateway(Protocol):
    """讀寫老師的線上學習單。"""

    async def fetch_worksheet(self, sheet_url: SheetUrl) -> WorksheetSnapshot:
        """讀取網址所指的工作表（沒有 gid 時讀第一個工作表，FR-006）。

        回傳顯示文字、合併儲存格、工作表總欄數與編輯權限。失敗時拋出 `DomainError`：
        `GOOGLE_NOT_CONFIGURED`、`SHEET_NOT_FOUND`、`WORKSHEET_NOT_FOUND`、`SHEET_ACCESS_DENIED`、
        `SHEET_UNAVAILABLE`。
        """
        ...

    def service_account_email(self) -> str:
        """應分享試算表的服務帳戶 email；未設定憑證時拋出 `GOOGLE_NOT_CONFIGURED`。"""
        ...

    async def write_cells(self, source: SheetSource, writes: list[CellWrite]) -> None:
        """把文字寫入指定儲存格。

        當下沒有編輯權限時拋出 `SHEET_WRITE_DENIED`，網路、逾時或 Google 暫時故障時拋出
        `SHEET_WRITE_UNAVAILABLE`；憑證無效仍使用 `GOOGLE_NOT_CONFIGURED`。
        """
        ...
