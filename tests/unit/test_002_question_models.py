"""子功能 002 domain 模型單元測試（FR-011、FR-012、FR-015、FR-018；data-model.md）。"""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest

from quiz_app.domain.questions import (
    Blank,
    CellPosition,
    CellRange,
    Question,
    QuestionKind,
    QuestionSet,
    SheetGrid,
    SheetSource,
)

EMAIL = "quiz-app@example-project.iam.gserviceaccount.com"
SOURCE = SheetSource(
    url="https://docs.google.com/spreadsheets/d/abc/edit#gid=7",
    spreadsheet_id="abc",
    spreadsheet_title="第三章 Guided Notes",
    worksheet_id=7,
    worksheet_title="學習單",
)


def _single(number: int, row: int = 5, fallback: bool = False) -> Question:
    return Question(number, QuestionKind.SINGLE, [Blank(None, CellPosition(row, 3), fallback)])


def _question_set(numbers: list[int], *, writable: bool = True) -> QuestionSet:
    return QuestionSet(
        activity_id="act-1",
        source=SOURCE,
        questions=[_single(n, row=10 + n) for n in numbers],
        imported_at=datetime(2026, 11, 24, 8, 30, tzinfo=UTC),
        writable=writable,
        service_account_email=None if writable else EMAIL,
    )


# ---------- CellPosition ----------


@pytest.mark.parametrize(
    ("row", "column", "expected"),
    [(1, 1, "A1"), (3, 26, "Z3"), (3, 27, "AA3"), (3, 28, "AB3"), (10, 703, "AAA10")],
)
def test_cell_position_to_a1(row: int, column: int, expected: str) -> None:
    assert CellPosition(row, column).to_a1() == expected


# ---------- CellRange ----------


def test_cell_range_contains_corners_and_excludes_outside() -> None:
    merged = CellRange(start_row=3, start_column=2, end_row=4, end_column=3)
    for row, column in [(3, 2), (3, 3), (4, 2), (4, 3)]:
        assert merged.contains(row, column)
    for row, column in [(2, 2), (5, 3), (3, 1), (4, 4)]:
        assert not merged.contains(row, column)


# ---------- SheetGrid ----------


def test_sheet_grid_cell_returns_empty_outside_rows() -> None:
    grid = SheetGrid(rows=[["a", "b"], ["c"]], merges=[], sheet_column_count=10)
    assert grid.cell(1, 2) == "b"
    assert grid.cell(2, 2) == ""  # 列長不足
    assert grid.cell(3, 1) == ""  # 超出列數
    assert grid.cell(0, 1) == ""
    assert grid.cell(1, 0) == ""
    assert grid.row_count() == 2
    assert grid.column_count() == 2


def test_sheet_grid_empty() -> None:
    grid = SheetGrid(rows=[], merges=[], sheet_column_count=26)
    assert grid.row_count() == 0
    assert grid.column_count() == 0


def test_sheet_grid_merged_range_at() -> None:
    merged = CellRange(2, 1, 4, 1)
    grid = SheetGrid(rows=[["x"]], merges=[merged], sheet_column_count=5)
    assert grid.merged_range_at(3, 1) == merged
    assert grid.merged_range_at(5, 1) is None
    assert grid.merged_range_at(3, 2) is None


# ---------- Question ----------


def test_question_counts_and_fallback() -> None:
    group = Question(
        1,
        QuestionKind.GROUP,
        [
            Blank(1, CellPosition(5, 4), False),
            Blank(2, CellPosition(6, 3), True),
        ],
    )
    assert group.blank_count() == 2
    assert group.uses_fallback() is True
    assert _single(2).uses_fallback() is False


def test_question_summary_has_no_position() -> None:
    summary = _single(3).to_summary()
    assert summary == {"number": 3, "kind": "SINGLE", "blank_count": 1, "uses_fallback": False}


# ---------- QuestionSet ----------


@pytest.mark.parametrize(
    ("numbers", "missing"),
    [([1, 2, 4, 5], [3]), ([1, 2, 3], []), ([2, 5], [1, 3, 4]), ([5, 1], [2, 3, 4])],
)
def test_missing_numbers(numbers: list[int], missing: list[int]) -> None:
    assert _question_set(numbers).missing_numbers() == missing


def test_summary_payload_matches_contract() -> None:
    payload = _question_set([1, 2, 4], writable=False).to_summary_payload()
    assert payload == {
        "activity_id": "act-1",
        "source": {
            "url": SOURCE.url,
            "spreadsheet_title": "第三章 Guided Notes",
            "worksheet_title": "學習單",
        },
        "imported_at": "2026-11-24T08:30:00Z",
        "writable": False,
        "service_account_email": EMAIL,
        "total": 3,
        "missing_numbers": [3],
        "questions": [
            {"number": 1, "kind": "SINGLE", "blank_count": 1, "uses_fallback": False},
            {"number": 2, "kind": "SINGLE", "blank_count": 1, "uses_fallback": False},
            {"number": 4, "kind": "SINGLE", "blank_count": 1, "uses_fallback": False},
        ],
    }


def test_summary_payload_hides_email_when_writable() -> None:
    question_set = QuestionSet(
        activity_id="act-1",
        source=SOURCE,
        questions=[_single(1)],
        imported_at=datetime(2026, 11, 24, 8, 30, tzinfo=UTC),
        writable=True,
        service_account_email="should-not-appear@example-project.iam.gserviceaccount.com",
    )
    assert question_set.to_summary_payload()["service_account_email"] is None


def test_summary_payload_contains_no_positions() -> None:
    text = json.dumps(_question_set([1, 2]).to_summary_payload())
    for key in ('"row"', '"column"', '"cell"', '"blanks"'):
        assert key not in text
