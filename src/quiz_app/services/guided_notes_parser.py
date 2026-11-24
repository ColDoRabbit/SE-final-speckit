"""GuidedNotesParser：依標題列與題號動態解析學習單（FR-008 ~ FR-013；research R-15）。

純函式、不連線、不依賴 Google API；所有位置都由標題文字、題號與合併儲存格推導，不寫死任何
儲存格位址、列號或欄號（憲章原則 V）。解析步驟見 diagrams/002-sequence-parse-guided-notes.puml。
"""

from __future__ import annotations

import re
import unicodedata

from quiz_app.domain.errors import DomainError, ErrorCode, ValidationError
from quiz_app.domain.questions import (
    Blank,
    CellPosition,
    HeaderLocation,
    Question,
    QuestionKind,
    SheetGrid,
)

_NUMBER = re.compile(r"^([1-9][0-9]*)(?:\.0+)?$")
_BLANK_LABEL = re.compile(r"^[（(]\s*([1-9][0-9]*)\s*[）)]")
_DETAIL_FIELD = "worksheet"


class GuidedNotesParser:
    """把工作表內容解析成題目清單（依學習單由上而下的順序，不含題目敘述）。"""

    HEADER_TITLES: tuple[str, str, str] = ("題號", "題目", "作答")

    def parse(self, grid: SheetGrid) -> list[Question]:
        """錯誤依序為 HEADER_NOT_FOUND → NO_QUESTIONS → DUPLICATE_QUESTION_NUMBER →
        INVALID_BLANK_LABELS；同一類的所有問題一起列在 details。"""
        header = self._locate_header(grid)
        starts = self._find_question_rows(grid, header)
        self._check_duplicate_numbers(grid, header, starts)
        questions: list[Question] = []
        problems: list[ValidationError] = []
        for index, (start_row, _number) in enumerate(starts):
            end_row = starts[index + 1][0] - 1 if index + 1 < len(starts) else grid.row_count()
            try:
                questions.append(self._build_question(grid, header, start_row, end_row))
            except DomainError as error:
                problems.extend(error.details)
        if problems:
            raise DomainError.of(ErrorCode.INVALID_BLANK_LABELS, problems)
        return questions

    def _locate_header(self, grid: SheetGrid) -> HeaderLocation:
        """第一個同時含「題號」「題目」「作答」（去除前後空白、完全相等）的列（FR-008）。"""
        best: dict[str, int] = {}
        for row in range(1, grid.row_count() + 1):
            found: dict[str, int] = {}
            for column in range(1, len(grid.rows[row - 1]) + 1):
                text = grid.cell(row, column).strip()
                if text in self.HEADER_TITLES and text not in found:
                    found[text] = column
            if len(found) == len(self.HEADER_TITLES):
                number, question, answer = (found[title] for title in self.HEADER_TITLES)
                return HeaderLocation(row, number, question, answer)
            if len(found) > len(best):
                best = found
        missing = [title for title in self.HEADER_TITLES if title not in best]
        details = [ValidationError(_DETAIL_FIELD, f"找不到「{title}」。") for title in missing]
        raise DomainError.of(ErrorCode.HEADER_NOT_FOUND, details)

    def _find_question_rows(self, grid: SheetGrid, header: HeaderLocation) -> list[tuple[int, int]]:
        """標題列下方「題號」欄為正整數（含「3.0」這類小數部分為 0 的數字）的列（FR-009）。"""
        starts: list[tuple[int, int]] = []
        for row in range(header.row + 1, grid.row_count() + 1):
            number = self._parse_number(grid.cell(row, header.number_column))
            if number is not None:
                starts.append((row, number))
        if not starts:
            raise DomainError.of(ErrorCode.NO_QUESTIONS)
        return starts

    def _check_duplicate_numbers(
        self, grid: SheetGrid, header: HeaderLocation, starts: list[tuple[int, int]]
    ) -> None:
        """同一題號出現在多個起點列時拒絕匯入（FR-012）；不自動合併成同一題組。"""
        rows_by_number: dict[int, list[int]] = {}
        for row, number in starts:
            rows_by_number.setdefault(number, []).append(row)
        details = [
            ValidationError(_DETAIL_FIELD, f"題號 {number}：第 {'、'.join(map(str, rows))} 列")
            for number, rows in rows_by_number.items()
            if len(rows) > 1
        ]
        if details:
            raise DomainError.of(ErrorCode.DUPLICATE_QUESTION_NUMBER, details)

    def _build_question(
        self, grid: SheetGrid, header: HeaderLocation, start_row: int, end_row: int
    ) -> Question:
        """依範圍內「作答」欄的子填空標籤判定單題或題組（FR-010），並決定作答位置（FR-011）。"""
        number = self._parse_number(grid.cell(start_row, header.number_column))
        assert number is not None  # 起點列一定有題號
        labels: list[tuple[int, int]] = []
        for row in range(start_row, end_row + 1):
            label = self._parse_blank_label(grid.cell(row, header.answer_column))
            if label is not None:
                labels.append((row, label))
        if not labels:
            cell, _ = self._resolve_answer_cell(grid, start_row, header.answer_column, False)
            return Question(number, QuestionKind.SINGLE, [Blank(None, cell, False)])
        found = [label for _, label in labels]
        expected = list(range(1, len(found) + 1))
        if found != expected:
            message = (
                f"題號 {number}：子填空標籤依序為{self._format_labels(found)}，"
                f"應為{self._format_labels(expected)}"
            )
            raise DomainError.of(
                ErrorCode.INVALID_BLANK_LABELS, [ValidationError(_DETAIL_FIELD, message)]
            )
        blanks = []
        for row, label in labels:
            cell, fallback = self._resolve_answer_cell(grid, row, header.answer_column, True)
            blanks.append(Blank(label, cell, fallback))
        return Question(number, QuestionKind.GROUP, blanks)

    @staticmethod
    def _parse_blank_label(text: str) -> int | None:
        """儲存格開頭的（n）或 (n)；括號與數字的全形、半形可混用（FR-010）。"""
        match = _BLANK_LABEL.match(GuidedNotesParser._normalize(text))
        return int(match.group(1)) if match else None

    @staticmethod
    def _resolve_answer_cell(
        grid: SheetGrid, row: int, column: int, is_group: bool
    ) -> tuple[CellPosition, bool]:
        """作答位置與是否為替代位置（FR-011）。

        - 單題：「作答」格；屬於合併範圍時取範圍左上角。
        - 題組：標籤右邊那格；標籤格與右格同屬一個合併範圍，或右格超出工作表欄數時，改用標籤格。
        """
        merged = grid.merged_range_at(row, column)
        if not is_group:
            if merged is not None:
                return CellPosition(merged.start_row, merged.start_column), False
            return CellPosition(row, column), False
        right = column + 1
        if right > grid.sheet_column_count or (merged is not None and merged.contains(row, right)):
            return CellPosition(row, column), True
        return CellPosition(row, right), False

    @staticmethod
    def _parse_number(text: str) -> int | None:
        """正整數題號；全形數字視同半形，「3.0」這類小數部分為 0 的數字視為整數（FR-009）。"""
        match = _NUMBER.match(GuidedNotesParser._normalize(text))
        return int(match.group(1)) if match else None

    @staticmethod
    def _normalize(text: str) -> str:
        """NFKC 正規化：全形數字、括號與句點轉為半形（中文字不受影響），並去除前後空白。"""
        return unicodedata.normalize("NFKC", text).strip()

    @staticmethod
    def _format_labels(labels: list[int]) -> str:
        return "".join(f"（{label}）" for label in labels)
