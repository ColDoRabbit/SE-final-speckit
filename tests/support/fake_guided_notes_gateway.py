"""測試用的 GuidedNotesGateway：不連線 Google、不使用真實憑證（憲章原則 III；research R-14）。"""

from __future__ import annotations

from collections.abc import Callable

from quiz_app.domain.errors import DomainError, ErrorCode, ValidationError
from quiz_app.domain.questions import (
    CellWrite,
    SheetGrid,
    SheetSource,
    SheetUrl,
    WorksheetSnapshot,
)

DEFAULT_EMAIL = "quiz-app@example-project.iam.gserviceaccount.com"


class FakeGuidedNotesGateway:
    """以 `(sheetId, 工作表名稱, SheetGrid)` 清單描述一份模擬試算表；第一個為「第一個工作表」。

    - `fail_with`：設定後 `fetch_worksheet` 直接拋出該錯誤碼。
    - `on_fetch`：回傳前呼叫，用來模擬「讀取期間」活動被改變（AC-023）。
    - `fetch_count`、`writes`：記錄呼叫次數與 `write_cells` 的內容。
    """

    def __init__(
        self,
        worksheets: list[tuple[int, str, SheetGrid]],
        *,
        spreadsheet_title: str = "測試學習單",
        writable: bool = True,
        email: str = DEFAULT_EMAIL,
    ) -> None:
        self.worksheets = list(worksheets)
        self.spreadsheet_title = spreadsheet_title
        self.writable = writable
        self.email = email
        self.fail_with: ErrorCode | None = None
        self.write_fail_with: ErrorCode | None = None
        self.on_fetch: Callable[[], None] | None = None
        self.fetch_count = 0
        self.write_count = 0
        self.writes: list[tuple[SheetSource, list[CellWrite]]] = []

    @classmethod
    def with_grid(
        cls, grid: SheetGrid, title: str = "學習單", sheet_id: int = 0
    ) -> FakeGuidedNotesGateway:
        """只有一個工作表的試算表。"""
        return cls([(sheet_id, title, grid)])

    def use_grid(self, grid: SheetGrid, title: str = "學習單", sheet_id: int = 0) -> None:
        """改為只有一個工作表、內容為 `grid` 的試算表。"""
        self.worksheets = [(sheet_id, title, grid)]

    async def fetch_worksheet(self, sheet_url: SheetUrl) -> WorksheetSnapshot:
        self.fetch_count += 1
        if self.fail_with is not None:
            raise self._error(self.fail_with)
        chosen = self._choose(sheet_url.worksheet_id)
        if chosen is None:
            raise DomainError.of(ErrorCode.WORKSHEET_NOT_FOUND)
        sheet_id, title, grid = chosen
        if self.on_fetch is not None:
            self.on_fetch()
        source = SheetSource(
            url=sheet_url.url,
            spreadsheet_id=sheet_url.spreadsheet_id,
            spreadsheet_title=self.spreadsheet_title,
            worksheet_id=sheet_id,
            worksheet_title=title,
        )
        return WorksheetSnapshot(source=source, grid=grid, writable=self.writable)

    def service_account_email(self) -> str:
        return self.email

    async def write_cells(self, source: SheetSource, writes: list[CellWrite]) -> None:
        self.write_count += 1
        if self.write_fail_with is not None:
            if self.write_fail_with is ErrorCode.SHEET_WRITE_DENIED:
                detail = f"請把試算表分享給「{self.email}」，並設為「編輯者」。"
                raise DomainError.of(
                    self.write_fail_with, [ValidationError("sheet_url", detail)]
                )
            raise DomainError.of(self.write_fail_with)
        self.writes.append((source, list(writes)))

    def _choose(self, worksheet_id: int | None) -> tuple[int, str, SheetGrid] | None:
        if worksheet_id is None:
            return self.worksheets[0] if self.worksheets else None
        return next((sheet for sheet in self.worksheets if sheet[0] == worksheet_id), None)

    def _error(self, code: ErrorCode) -> DomainError:
        if code is ErrorCode.SHEET_ACCESS_DENIED:
            detail = (
                f"請把試算表分享給「{self.email}」，"
                "權限至少為「檢視者」（之後匯出答案需要「編輯者」）。"
            )
            return DomainError.of(code, [ValidationError("sheet_url", detail)])
        return DomainError.of(code)
