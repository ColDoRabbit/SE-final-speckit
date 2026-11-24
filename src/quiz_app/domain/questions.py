"""子功能 002 的題目與試算表模型（data-model.md；diagrams/002-class.puml 的 domain 套件）。

列號與欄號一律為從 1 起算的試算表列號與欄號。本模組不得 import 任何 Google 或網路套件，
讓解析邏輯可以只用模擬資料測試（research R-15）。
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from urllib.parse import parse_qs, urlsplit

from quiz_app.domain.errors import DomainError, ErrorCode, ValidationError

_SHEET_HOST = "docs.google.com"
_SHEET_PATH = re.compile(r"^/spreadsheets/d/([A-Za-z0-9_-]{20,})(?:/.*)?$")
_URL_EXAMPLE = "網址應類似 https://docs.google.com/spreadsheets/d/…/edit#gid=…"


class QuestionKind(StrEnum):
    """題型（FR-010）。"""

    SINGLE = "SINGLE"
    GROUP = "GROUP"


@dataclass(frozen=True)
class SheetUrl:
    """老師輸入的 Google 試算表網址（FR-004、FR-006；research R-16）。

    `worksheet_id` 為網址中的 gid；`None` 代表讀取第一個工作表。
    """

    url: str
    spreadsheet_id: str
    worksheet_id: int | None

    @staticmethod
    def parse(url: str) -> SheetUrl:
        """只接受 https://docs.google.com/spreadsheets/d/{id}；gid 取自 `#`、`?`、`&` 後的 `gid=`。

        有多個 gid 時以 `#` 後面的為準；不符時拋出 `INVALID_SHEET_URL`（FR-004）。
        """
        text = url.strip()
        parts = urlsplit(text)
        match = _SHEET_PATH.match(parts.path)
        if parts.scheme != "https" or parts.netloc.lower() != _SHEET_HOST or match is None:
            raise SheetUrl._invalid()
        gid_text = SheetUrl._gid(parts.fragment) or SheetUrl._gid(parts.query)
        if gid_text is not None and not gid_text.isdigit():
            raise SheetUrl._invalid()
        worksheet_id = int(gid_text) if gid_text is not None else None
        return SheetUrl(url=text, spreadsheet_id=match.group(1), worksheet_id=worksheet_id)

    @staticmethod
    def _gid(component: str) -> str | None:
        values = parse_qs(component, keep_blank_values=True).get("gid")
        return values[-1] if values else None

    @staticmethod
    def _invalid() -> DomainError:
        detail = ValidationError("sheet_url", _URL_EXAMPLE)
        return DomainError.of(ErrorCode.INVALID_SHEET_URL, [detail])


@dataclass(frozen=True)
class SheetSource:
    """題目清單的來源試算表與工作表（FR-015、FR-018）。"""

    url: str
    spreadsheet_id: str
    spreadsheet_title: str
    worksheet_id: int
    worksheet_title: str


@dataclass(frozen=True)
class CellRange:
    """合併儲存格範圍；1 起算、含頭含尾（FR-011）。"""

    start_row: int
    start_column: int
    end_row: int
    end_column: int

    def contains(self, row: int, column: int) -> bool:
        """該儲存格是否在範圍內。"""
        return (
            self.start_row <= row <= self.end_row and self.start_column <= column <= self.end_column
        )


@dataclass(frozen=True)
class SheetGrid:
    """一個工作表的顯示文字與合併儲存格（FR-008 ~ FR-011）。

    `rows[r-1][c-1]` 為第 r 列第 c 欄，每列長度可不同；`sheet_column_count` 為工作表總欄數。
    """

    rows: list[list[str]]
    merges: list[CellRange]
    sheet_column_count: int

    def cell(self, row: int, column: int) -> str:
        """取得儲存格文字；超出 `rows` 範圍回傳空字串。"""
        if row < 1 or column < 1 or row > len(self.rows):
            return ""
        values = self.rows[row - 1]
        return values[column - 1] if column <= len(values) else ""

    def merged_range_at(self, row: int, column: int) -> CellRange | None:
        """包含該儲存格的合併範圍；沒有時回傳 None。"""
        for merged in self.merges:
            if merged.contains(row, column):
                return merged
        return None

    def row_count(self) -> int:
        """有內容的列數。"""
        return len(self.rows)

    def column_count(self) -> int:
        """有內容的欄數（最長一列的長度）。"""
        return max((len(values) for values in self.rows), default=0)


@dataclass(frozen=True)
class WorksheetSnapshot:
    """gateway 讀取到的工作表內容（FR-005 ~ FR-007）。"""

    source: SheetSource
    grid: SheetGrid
    writable: bool


@dataclass(frozen=True)
class HeaderLocation:
    """標題列位置（FR-008）；`question_column` 只用來定位標題列，不讀取題目敘述。"""

    row: int
    number_column: int
    question_column: int
    answer_column: int


@dataclass(frozen=True)
class CellPosition:
    """儲存格位置（FR-015）。"""

    row: int
    column: int

    def to_a1(self) -> str:
        """轉為 A1 表示法，例如 (3, 28) → "AB3"。"""
        letters = ""
        remaining = self.column
        while remaining > 0:
            remaining, offset = divmod(remaining - 1, 26)
            letters = chr(ord("A") + offset) + letters
        return f"{letters}{self.row}"


@dataclass(frozen=True)
class Blank:
    """一個填空；`cell` 為作答位置（FR-011）。單題的 `label` 為 None。"""

    label: int | None
    cell: CellPosition
    uses_fallback: bool


@dataclass(frozen=True)
class Question:
    """學習單中的一題；題組在搶答時是一個作答單位（FR-009、FR-010）。"""

    number: int
    kind: QuestionKind
    blanks: list[Blank]

    def blank_count(self) -> int:
        """填空數；單題為 1。"""
        return len(self.blanks)

    def uses_fallback(self) -> bool:
        """是否有子填空使用替代位置（FR-011、FR-018）。"""
        return any(blank.uses_fallback for blank in self.blanks)

    def to_summary(self) -> dict[str, object]:
        """題目清單的一列；不含位置（FR-018）。"""
        return {
            "number": self.number,
            "kind": self.kind.value,
            "blank_count": self.blank_count(),
            "uses_fallback": self.uses_fallback(),
        }


@dataclass(frozen=True)
class QuestionSet:
    """一個活動目前的題目清單；重新匯入時整份取代（FR-013 ~ FR-016）。不保存題目敘述。"""

    activity_id: str
    source: SheetSource
    questions: list[Question]
    imported_at: datetime
    writable: bool
    service_account_email: str | None

    def missing_numbers(self) -> list[int]:
        """1 到最大題號之間沒有出現的題號（FR-012 的提醒）。"""
        numbers = {question.number for question in self.questions}
        return [number for number in range(1, max(numbers, default=0) + 1) if number not in numbers]

    def to_summary_payload(self) -> dict[str, object]:
        """API 回應的 QuestionSetView（contracts/http-api.md）；不含任何填空位置。"""
        imported_at = self.imported_at.astimezone(UTC).isoformat().replace("+00:00", "Z")
        return {
            "activity_id": self.activity_id,
            "source": {
                "url": self.source.url,
                "spreadsheet_title": self.source.spreadsheet_title,
                "worksheet_title": self.source.worksheet_title,
            },
            "imported_at": imported_at,
            "writable": self.writable,
            "service_account_email": None if self.writable else self.service_account_email,
            "total": len(self.questions),
            "missing_numbers": self.missing_numbers(),
            "questions": [question.to_summary() for question in self.questions],
        }


@dataclass(frozen=True)
class CellWrite:
    """寫入一個儲存格的完整文字（預留給後續匯出子功能；research R-14）。"""

    cell: CellPosition
    text: str
