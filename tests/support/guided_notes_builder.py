"""產生模擬的 Guided Notes 學習單（SheetGrid），供解析、服務與 API 測試使用（research R-14）。

預設版面與助教範本一致：上方 2 列標題文字與 1 列空白、標題列「題號｜題目｜作答｜（答案欄）」
（「作答」標題與右邊的答案欄合併）、每題之間 1 列空白分隔列；題目欄填入假的題目敘述，用來驗證
系統不會保存題目敘述（FR-015）。

變形選項（憲章原則 V）：
- `shift_rows`、`shift_columns`：整個表格往下、往右平移（AC-003）。
- `column_order`：三個標題欄的順序；答案欄永遠緊接在「作答」右邊（AC-009）。
- `extra_columns`：在指定位置插入其他欄位，例如「備註」（AC-009）。
- `extra_blank_rows`：題目之間多插入的空白列數（AC-009）。
- `answer_is_last_column`：「作答」是工作表最後一欄、沒有答案欄（AC-025）。

`BuiltSheet.expected_answer_cell(number, label)` 依 FR-011 回傳該填空應有的作答位置。
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from quiz_app.domain.questions import CellPosition, CellRange, SheetGrid

TITLES = ("題號", "題目", "作答")
_KEY_BY_TITLE = {"題號": "number", "題目": "question", "作答": "answer"}


@dataclass(frozen=True)
class QuestionSpec:
    """一題的版面設定；`labels` 為空時是單題。"""

    number: str
    labels: tuple[str, ...] = ()
    merge_number: bool = True
    number_on_every_row: bool = False
    merge_label_with_right: frozenset[int] = frozenset()
    merge_answer_down: bool = False


def single(number: int | str, *, merge_answer_down: bool = False) -> QuestionSpec:
    """單題；`merge_answer_down` 時「作答」格與下一列合併（AC-026）。"""
    return QuestionSpec(str(number), merge_answer_down=merge_answer_down)


def group(
    number: int | str,
    blank_count: int,
    *,
    half_width: bool = False,
    suffix: str = "",
    merge_number: bool = True,
    number_on_every_row: bool = False,
    merge_label_with_right: Sequence[int] = (),
) -> QuestionSpec:
    """題組；標籤為（1）…（n）或 (1)…(n)。`merge_label_with_right` 為要與右格合併的標籤編號。"""
    template = "({})" if half_width else "（{}）"
    labels = tuple(template.format(index) + suffix for index in range(1, blank_count + 1))
    return QuestionSpec(
        str(number),
        labels,
        merge_number=merge_number,
        number_on_every_row=number_on_every_row,
        merge_label_with_right=frozenset(merge_label_with_right),
    )


def group_with_labels(number: int | str, labels: Sequence[str]) -> QuestionSpec:
    """自訂標籤文字的題組，用來測試不連續、重複或混用的標籤。"""
    return QuestionSpec(str(number), tuple(labels))


def _number_value(text: str) -> int | None:
    try:
        value = float(text.strip())
    except ValueError:
        return None
    return int(value) if value.is_integer() and value > 0 else None


@dataclass
class BuiltSheet:
    """產生的學習單與預期結果。"""

    grid: SheetGrid
    header_row: int
    columns: dict[str, int]
    question_texts: list[str]
    start_rows: list[int]
    _expected: dict[tuple[int, int | None], tuple[CellPosition, bool]] = field(default_factory=dict)

    def expected_answer_cell(self, number: int, label: int | None = None) -> CellPosition:
        """該填空依 FR-011 應有的作答位置。"""
        return self._expected[(number, label)][0]

    def expected_fallback(self, number: int, label: int | None = None) -> bool:
        """該填空是否應使用替代位置。"""
        return self._expected[(number, label)][1]


@dataclass
class _Layout:
    shift_rows: int
    shift_columns: int
    keys: list[str]
    rows: list[dict[str, str]] = field(default_factory=list)
    merges: list[CellRange] = field(default_factory=list)

    def column(self, key: str) -> int:
        return self.shift_columns + self.keys.index(key) + 1

    def add_row(self, values: dict[str, str] | None = None) -> int:
        self.rows.append(dict(values or {}))
        return self.shift_rows + len(self.rows)

    def to_grid(self, sheet_column_count: int) -> SheetGrid:
        grid_rows: list[list[str]] = [[] for _ in range(self.shift_rows)]
        for values in self.rows:
            cells = {self.column(key): text for key, text in values.items() if text}
            width = max(cells, default=0)
            grid_rows.append([cells.get(column, "") for column in range(1, width + 1)])
        while grid_rows and not grid_rows[-1]:
            grid_rows.pop()  # Sheets API 省略尾端空白列
        return SheetGrid(grid_rows, list(self.merges), sheet_column_count)


def _column_keys(
    column_order: Sequence[str],
    extra_columns: Sequence[tuple[int, str]],
    answer_is_last_column: bool,
) -> list[str]:
    keys = [_KEY_BY_TITLE[title] for title in column_order]
    for position, name in extra_columns:
        keys.insert(position, f"extra:{name}")
    if answer_is_last_column:
        keys.remove("answer")
        keys.append("answer")
    else:
        keys.insert(keys.index("answer") + 1, "answer_slot")
    return keys


def build_guided_notes(
    questions: Sequence[QuestionSpec],
    *,
    shift_rows: int = 0,
    shift_columns: int = 0,
    column_order: Sequence[str] = TITLES,
    extra_columns: Sequence[tuple[int, str]] = (),
    extra_blank_rows: int = 0,
    answer_is_last_column: bool = False,
    sheet_column_count: int | None = None,
    header_titles: Sequence[str] = TITLES,
    title_rows: Sequence[str] = ("第三章 Guided Notes", "請在作答欄填入答案"),
    repeat_header_before: int | None = None,
) -> BuiltSheet:
    """依題目設定產生學習單；`header_titles` 依 `題號、題目、作答` 的順序覆寫標題文字。"""
    layout = _Layout(
        shift_rows, shift_columns, _column_keys(column_order, extra_columns, answer_is_last_column)
    )
    number_col, answer_col = layout.column("number"), layout.column("answer")
    has_slot = "answer_slot" in layout.keys

    for text in title_rows:
        layout.add_row({"number": text})
    layout.add_row()

    header_values = dict(zip(("number", "question", "answer"), header_titles, strict=True))
    header_values.update(
        {key: key.split(":", 1)[1] for key in layout.keys if key.startswith("extra:")}
    )

    def add_header() -> int:
        row = layout.add_row(header_values)
        if has_slot:
            layout.merges.append(CellRange(row, answer_col, row, answer_col + 1))
        return row

    header_row = add_header()
    built = BuiltSheet(
        grid=SheetGrid([], [], 0),
        header_row=header_row,
        columns={key: layout.column(key) for key in layout.keys},
        question_texts=[],
        start_rows=[],
    )

    for index, spec in enumerate(questions):
        separators = 1 + extra_blank_rows if index > 0 else 0
        for _ in range(separators):
            layout.add_row()
        if repeat_header_before == index:
            add_header()
        text = f"題目敘述第 {index + 1} 題：請說明光合作用的反應物"
        built.question_texts.append(text)
        number = _number_value(spec.number)
        if not spec.labels:
            row = layout.add_row({"number": spec.number, "question": text, "answer": ""})
            built.start_rows.append(row)
            if spec.merge_answer_down:
                layout.add_row()
                layout.merges.append(CellRange(row, answer_col, row + 1, answer_col))
            if number is not None:
                built._expected[(number, None)] = (CellPosition(row, answer_col), False)
            continue
        first_row = 0
        for label_index, label in enumerate(spec.labels):
            show_number = label_index == 0 or spec.number_on_every_row
            row = layout.add_row(
                {
                    "number": spec.number if show_number else "",
                    "question": text if label_index == 0 else "",
                    "answer": label,
                }
            )
            if label_index == 0:
                first_row = row
                built.start_rows.append(row)
            merged_with_right = (label_index + 1) in spec.merge_label_with_right
            if merged_with_right and has_slot:
                layout.merges.append(CellRange(row, answer_col, row, answer_col + 1))
            if number is not None:
                fallback = answer_is_last_column or merged_with_right
                cell = CellPosition(row, answer_col if fallback else answer_col + 1)
                built._expected[(number, label_index + 1)] = (cell, fallback)
        last_row = first_row + len(spec.labels) - 1
        if spec.merge_number and not spec.number_on_every_row and last_row > first_row:
            layout.merges.append(CellRange(first_row, number_col, last_row, number_col))

    total_columns = shift_columns + len(layout.keys)
    if sheet_column_count is None:
        sheet_column_count = total_columns if answer_is_last_column else total_columns + 5
    built.grid = layout.to_grid(sheet_column_count)
    return built
