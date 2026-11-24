"""GuidedNotesParser 單元測試（FR-008 ~ FR-013；AC-001 ~ AC-003、AC-005、AC-009、AC-010、AC-020、
AC-021、AC-027、AC-028；憲章原則 V：版面平移、欄位順序改變、插入欄與空白列時結果不變）。
"""

from __future__ import annotations

import pytest
from support.guided_notes_builder import (
    BuiltSheet,
    build_guided_notes,
    group,
    group_with_labels,
    single,
)

from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.questions import Question, QuestionKind, SheetGrid
from quiz_app.services.guided_notes_parser import GuidedNotesParser

TEMPLATE = [group(1, 2), group(2, 2), single(3), single(4)]


def _parse(sheet: BuiltSheet | SheetGrid) -> list[Question]:
    grid = sheet.grid if isinstance(sheet, BuiltSheet) else sheet
    return GuidedNotesParser().parse(grid)


def _error(sheet: BuiltSheet | SheetGrid) -> DomainError:
    with pytest.raises(DomainError) as caught:
        _parse(sheet)
    return caught.value


def _summaries(questions: list[Question]) -> list[dict[str, object]]:
    return [question.to_summary() for question in questions]


# ---------- 標題列（FR-008） ----------


def test_header_titles_with_spaces_are_located() -> None:
    sheet = build_guided_notes(
        [single(n) for n in range(1, 4)], header_titles=(" 題號 ", "題目 ", " 作答")
    )
    assert [q.number for q in _parse(sheet)] == [1, 2, 3]


def test_002_ac_005_renamed_title_reports_missing_title() -> None:
    error = _error(build_guided_notes([single(1)], header_titles=("題號", "題目", "答案")))
    assert error.code is ErrorCode.HEADER_NOT_FOUND
    assert [detail.message for detail in error.details] == ["找不到「作答」。"]


def test_titles_split_across_rows_are_not_a_header() -> None:
    grid = SheetGrid(
        rows=[["題號", "題目"], ["", "", "作答"], ["1", "題目敘述", ""]],
        merges=[],
        sheet_column_count=10,
    )
    error = _error(grid)
    assert error.code is ErrorCode.HEADER_NOT_FOUND
    assert [detail.message for detail in error.details] == ["找不到「作答」。"]


def test_sheet_without_any_title_lists_all_missing() -> None:
    grid = SheetGrid(rows=[["隨便"], ["1", "2"]], merges=[], sheet_column_count=5)
    error = _error(grid)
    assert [detail.message for detail in error.details] == [
        "找不到「題號」。",
        "找不到「題目」。",
        "找不到「作答」。",
    ]


def test_repeated_header_row_is_skipped() -> None:
    sheet = build_guided_notes([single(n) for n in range(1, 7)], repeat_header_before=3)
    assert [q.number for q in _parse(sheet)] == [1, 2, 3, 4, 5, 6]


# ---------- 題目起點列（FR-009） ----------


@pytest.mark.parametrize("text", ["3", " 3 ", "3.0", "3.00"])
def test_integer_like_numbers_are_question_numbers(text: str) -> None:
    sheet = build_guided_notes([single(1), single(2), single(text)])
    assert [q.number for q in _parse(sheet)] == [1, 2, 3]


def test_one_point_zero_is_question_one() -> None:
    assert [q.number for q in _parse(build_guided_notes([single("1.0")]))] == [1]


@pytest.mark.parametrize("text", ["例", "3.5", "3.01", "-1", "0", "0.0", ""])
def test_non_positive_integers_are_not_start_rows(text: str) -> None:
    sheet = build_guided_notes([single(1), single(text)])
    questions = _parse(sheet)
    assert [q.number for q in questions] == [1]
    assert questions[0].kind is QuestionKind.SINGLE


def test_002_ac_001_six_single_questions() -> None:
    questions = _parse(build_guided_notes([single(n) for n in range(1, 7)]))
    assert [q.number for q in questions] == [1, 2, 3, 4, 5, 6]
    assert all(q.kind is QuestionKind.SINGLE and q.blank_count() == 1 for q in questions)


def test_002_ac_002_two_groups_and_two_singles() -> None:
    questions = _parse(build_guided_notes(TEMPLATE))
    assert [(q.number, q.kind, q.blank_count()) for q in questions] == [
        (1, QuestionKind.GROUP, 2),
        (2, QuestionKind.GROUP, 2),
        (3, QuestionKind.SINGLE, 1),
        (4, QuestionKind.SINGLE, 1),
    ]
    assert [blank.label for blank in questions[0].blanks] == [1, 2]
    assert questions[2].blanks[0].label is None


def test_group_with_unmerged_number_cell_is_still_one_group() -> None:
    questions = _parse(build_guided_notes([group(1, 3, merge_number=False), single(2)]))
    assert [(q.number, q.kind, q.blank_count()) for q in questions] == [
        (1, QuestionKind.GROUP, 3),
        (2, QuestionKind.SINGLE, 1),
    ]


def test_002_ac_003_shifted_table_same_result() -> None:
    original = _summaries(_parse(build_guided_notes(TEMPLATE)))
    shifted = _summaries(_parse(build_guided_notes(TEMPLATE, shift_rows=5, shift_columns=2)))
    assert shifted == original


def test_002_ac_009_reordered_columns_extra_column_and_blank_rows_same_result() -> None:
    original = _summaries(_parse(build_guided_notes(TEMPLATE)))
    variant = build_guided_notes(
        TEMPLATE,
        column_order=("題號", "作答", "題目"),
        extra_columns=[(1, "備註")],
        extra_blank_rows=2,
    )
    assert variant.columns["answer"] < variant.columns["question"]
    assert _summaries(_parse(variant)) == original


def test_002_ac_010_no_question_numbers() -> None:
    error = _error(build_guided_notes([]))
    assert error.code is ErrorCode.NO_QUESTIONS


# ---------- 題號檢查（FR-012） ----------


def test_002_ac_027_duplicate_numbers_report_rows() -> None:
    sheet = build_guided_notes([single(1), single(3), single(3)])
    error = _error(sheet)
    assert error.code is ErrorCode.DUPLICATE_QUESTION_NUMBER
    first, second = sheet.start_rows[1], sheet.start_rows[2]
    assert [detail.message for detail in error.details] == [f"題號 3：第 {first}、{second} 列"]


def test_number_and_decimal_form_are_duplicates() -> None:
    error = _error(build_guided_notes([single(3), single("3.0")]))
    assert error.code is ErrorCode.DUPLICATE_QUESTION_NUMBER


def test_number_repeated_on_every_group_row_is_duplicate() -> None:
    sheet = build_guided_notes([group(1, 2, number_on_every_row=True), single(2)])
    error = _error(sheet)
    assert error.code is ErrorCode.DUPLICATE_QUESTION_NUMBER
    first = sheet.start_rows[0]
    assert [detail.message for detail in error.details] == [f"題號 1：第 {first}、{first + 1} 列"]
    assert "只保留第一列的題號或把題號儲存格合併" in error.message


def test_002_ac_028_gap_in_numbers_is_allowed() -> None:
    questions = _parse(build_guided_notes([single(n) for n in (1, 2, 4, 5)]))
    assert [q.number for q in questions] == [1, 2, 4, 5]


# ---------- 子填空標籤（FR-010） ----------


@pytest.mark.parametrize(
    "labels",
    [["（1）", "（3）"], ["（2）", "（3）"], ["（1）", "（1）"], ["（1）", "（2）", "（2）"]],
)
def test_002_ac_020_invalid_labels(labels: list[str]) -> None:
    error = _error(build_guided_notes([single(1), group_with_labels(2, labels)]))
    assert error.code is ErrorCode.INVALID_BLANK_LABELS
    assert len(error.details) == 1
    assert error.details[0].message.startswith("題號 2：")


def test_invalid_labels_in_several_questions_are_all_listed() -> None:
    sheet = build_guided_notes(
        [group_with_labels(1, ["（2）"]), single(2), group_with_labels(3, ["（1）", "（3）"])]
    )
    error = _error(sheet)
    assert [detail.message.split("：")[0] for detail in error.details] == ["題號 1", "題號 3"]


def test_002_ac_021_half_width_labels() -> None:
    questions = _parse(build_guided_notes([group(1, 2, half_width=True)]))
    assert (questions[0].kind, questions[0].blank_count()) == (QuestionKind.GROUP, 2)


@pytest.mark.parametrize(
    "labels", [["（1）", "(2)"], ["(1)光合作用", "（2） 呼吸作用"], ["( 1 )", "（ 2 ）"]]
)
def test_mixed_and_suffixed_labels(labels: list[str]) -> None:
    questions = _parse(build_guided_notes([group_with_labels(1, labels)]))
    assert [blank.label for blank in questions[0].blanks] == [1, 2]


# ---------- 錯誤順序與題目敘述 ----------


def test_header_error_has_priority() -> None:
    sheet = build_guided_notes([single(1), single(1)], header_titles=("題號", "題目", "答案"))
    assert _error(sheet).code is ErrorCode.HEADER_NOT_FOUND


def test_duplicate_has_priority_over_labels() -> None:
    sheet = build_guided_notes([group_with_labels(1, ["（2）"]), single(1)])
    assert _error(sheet).code is ErrorCode.DUPLICATE_QUESTION_NUMBER


def test_question_text_is_not_kept() -> None:
    sheet = build_guided_notes(TEMPLATE)
    text = repr(_parse(sheet))
    for question_text in sheet.question_texts:
        assert question_text not in text


# ---------- 全形數字（FR-009、FR-010；2026-11-25 補充） ----------


@pytest.mark.parametrize("text", ["３", "３．０", " ３ "])
def test_full_width_question_numbers(text: str) -> None:
    sheet = build_guided_notes([single(1), single(2), single(text)])
    assert [q.number for q in _parse(sheet)] == [1, 2, 3]


@pytest.mark.parametrize(
    "labels", [["（１）", "（２）"], ["(１)", "（2）"], ["（１）光合作用", "（２）呼吸作用"]]
)
def test_full_width_label_digits(labels: list[str]) -> None:
    questions = _parse(build_guided_notes([group_with_labels(1, labels), single(2)]))
    assert (questions[0].kind, [blank.label for blank in questions[0].blanks]) == (
        QuestionKind.GROUP,
        [1, 2],
    )


def test_full_width_and_half_width_number_are_duplicates() -> None:
    error = _error(build_guided_notes([single(3), single("３")]))
    assert error.code is ErrorCode.DUPLICATE_QUESTION_NUMBER


def test_full_width_labels_still_checked_for_order() -> None:
    error = _error(build_guided_notes([group_with_labels(1, ["（１）", "（３）"])]))
    assert error.code is ErrorCode.INVALID_BLANK_LABELS
