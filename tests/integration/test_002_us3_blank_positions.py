"""US-03 整合測試：匯出功能取得每個填空格的位置。

對應 FR-011、FR-015；AC-003、AC-012、AC-013、AC-024 ~ AC-026。

透過 HTTP 匯入後，從 QuestionRepository 取出 QuestionSet 比對作答位置（位置不出現在 API 回應中，
只保存在伺服器供後續匯出子功能使用）。
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from support.guided_notes_builder import BuiltSheet, build_guided_notes, group, single

from quiz_app.domain.questions import CellPosition, CellRange, QuestionSet, SheetGrid

TEMPLATE = [group(1, 2), group(2, 2), single(3), single(4)]


@pytest.fixture
def activity(seed_activity: Callable[..., Any]) -> Any:
    return seed_activity(["第一組", "第二組"])


@pytest.fixture
def import_sheet(
    activity: Any, teacher_token: str, import_questions: Any, fake_gateway: Any, container: Any
) -> Callable[[SheetGrid], QuestionSet]:
    def _import(grid: SheetGrid) -> QuestionSet:
        fake_gateway.use_grid(grid)
        response = import_questions(teacher_token)
        assert response.status_code == 200, response.text
        stored = container.question_repository.find_by_activity(activity.activity_id)
        assert stored is not None
        return stored

    return _import


def _blank(question_set: QuestionSet, number: int, label: int | None = None) -> Any:
    question = next(q for q in question_set.questions if q.number == number)
    return next(blank for blank in question.blanks if blank.label == label)


def _assert_all_expected(question_set: QuestionSet, sheet: BuiltSheet) -> None:
    for question in question_set.questions:
        for blank in question.blanks:
            assert blank.cell == sheet.expected_answer_cell(question.number, blank.label)
            assert blank.uses_fallback == sheet.expected_fallback(question.number, blank.label)


def test_002_ac_012_single_blank_is_answer_cell_on_start_row(
    import_sheet: Callable[[SheetGrid], QuestionSet],
) -> None:
    sheet = build_guided_notes(TEMPLATE)
    question_set = import_sheet(sheet.grid)
    blank = _blank(question_set, 3)
    # 第 3 題是第 3 個題目起點列；位置＝起點列 ×「作答」欄（不依賴產生器的預期值計算）
    assert blank.cell == CellPosition(sheet.start_rows[2], sheet.columns["answer"])
    assert blank.uses_fallback is False


def test_002_ac_013_group_blanks_are_right_of_labels(
    import_sheet: Callable[[SheetGrid], QuestionSet],
) -> None:
    sheet = build_guided_notes(TEMPLATE)
    question_set = import_sheet(sheet.grid)
    first_row, answer = sheet.start_rows[0], sheet.columns["answer"]
    assert _blank(question_set, 1, 1).cell == CellPosition(first_row, answer + 1)
    assert _blank(question_set, 1, 2).cell == CellPosition(first_row + 1, answer + 1)
    assert not _blank(question_set, 1, 1).uses_fallback
    _assert_all_expected(question_set, sheet)


def test_002_ac_024_label_merged_with_right_cell_uses_label_cell(
    import_sheet: Callable[[SheetGrid], QuestionSet],
) -> None:
    sheet = build_guided_notes([group(1, 2), group(2, 2, merge_label_with_right=[1]), single(3)])
    question_set = import_sheet(sheet.grid)
    label_row = sheet.start_rows[1]
    fallback = _blank(question_set, 2, 1)
    assert fallback.cell == CellPosition(label_row, sheet.columns["answer"])
    assert fallback.uses_fallback is True
    assert _blank(question_set, 2, 2).uses_fallback is False  # 只有（1）合併
    _assert_all_expected(question_set, sheet)


def test_002_ac_025_answer_column_is_last_column(
    import_sheet: Callable[[SheetGrid], QuestionSet],
) -> None:
    sheet = build_guided_notes(TEMPLATE, answer_is_last_column=True)
    assert sheet.grid.sheet_column_count == sheet.columns["answer"]
    question_set = import_sheet(sheet.grid)
    for number in (1, 2):
        for label in (1, 2):
            blank = _blank(question_set, number, label)
            assert blank.cell.column == sheet.columns["answer"]
            assert blank.uses_fallback is True
    assert _blank(question_set, 3).uses_fallback is False  # 單題不受影響
    _assert_all_expected(question_set, sheet)


def test_002_ac_026_merged_single_answer_uses_top_left(
    import_sheet: Callable[[SheetGrid], QuestionSet],
) -> None:
    sheet = build_guided_notes([single(1), single(2, merge_answer_down=True), single(3)])
    question_set = import_sheet(sheet.grid)
    merged = sheet.grid.merged_range_at(sheet.start_rows[1] + 1, sheet.columns["answer"])
    assert merged is not None
    assert _blank(question_set, 2).cell == CellPosition(merged.start_row, merged.start_column)
    _assert_all_expected(question_set, sheet)


def test_002_ac_026_single_answer_merged_from_above_uses_top_left(
    import_sheet: Callable[[SheetGrid], QuestionSet],
) -> None:
    """起點列的「作答」格屬於從上一列開始的合併範圍時，同樣取左上角。"""
    sheet = build_guided_notes([single(1), single(2)])
    start, answer = sheet.start_rows[1], sheet.columns["answer"]
    merges = [*sheet.grid.merges]
    merges.append(CellRange(start - 1, answer, start, answer))
    grid = SheetGrid(sheet.grid.rows, merges, sheet.grid.sheet_column_count)
    assert _blank(import_sheet(grid), 2).cell == CellPosition(start - 1, answer)


def test_002_ac_003_positions_follow_shift(
    import_sheet: Callable[[SheetGrid], QuestionSet],
) -> None:
    original = import_sheet(build_guided_notes(TEMPLATE).grid)
    shifted_sheet = build_guided_notes(TEMPLATE, shift_rows=5, shift_columns=2)
    shifted = import_sheet(shifted_sheet.grid)
    for before, after in zip(original.questions, shifted.questions, strict=True):
        for blank_before, blank_after in zip(before.blanks, after.blanks, strict=True):
            assert blank_after.cell == CellPosition(
                blank_before.cell.row + 5, blank_before.cell.column + 2
            )
    _assert_all_expected(shifted, shifted_sheet)


def test_positions_with_reordered_columns(
    import_sheet: Callable[[SheetGrid], QuestionSet],
) -> None:
    """憲章原則 V：欄位順序改變並插入其他欄與空白列時，位置仍依標題列推導。"""
    sheet = build_guided_notes(
        TEMPLATE,
        column_order=("題號", "作答", "題目"),
        extra_columns=[(1, "備註")],
        extra_blank_rows=2,
    )
    _assert_all_expected(import_sheet(sheet.grid), sheet)


def test_right_cell_with_content_is_still_used(
    import_sheet: Callable[[SheetGrid], QuestionSet],
) -> None:
    """右格已有內容（例如上次匯出的答案）時仍照常使用右格，之後匯出會覆寫（FR-011）。"""
    sheet = build_guided_notes(TEMPLATE)
    rows = [list(row) for row in sheet.grid.rows]
    label_row, right = sheet.start_rows[0], sheet.columns["answer"] + 1
    target = rows[label_row - 1]
    target.extend([""] * (right - len(target)))
    target[right - 1] = "上次匯出的答案"
    grid = SheetGrid(rows, sheet.grid.merges, sheet.grid.sheet_column_count)
    blank = _blank(import_sheet(grid), 1, 1)
    assert blank.cell == CellPosition(label_row, right)
    assert blank.uses_fallback is False


def test_question_text_is_not_stored(import_sheet: Callable[[SheetGrid], QuestionSet]) -> None:
    sheet = build_guided_notes(TEMPLATE)
    stored = repr(import_sheet(sheet.grid))
    for question_text in sheet.question_texts:
        assert question_text not in stored
