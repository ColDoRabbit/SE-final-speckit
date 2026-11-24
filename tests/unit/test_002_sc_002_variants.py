"""SC-002、SC-003：助教範本＋4 份變形學習單的解析結果 100% 正確（憲章原則 V）。

檢查題數、題型、子填空數，以及每個作答位置。
"""

from __future__ import annotations

from typing import Any

import pytest
from support.guided_notes_builder import QuestionSpec, build_guided_notes, group, single

from quiz_app.domain.questions import QuestionKind
from quiz_app.services.guided_notes_parser import GuidedNotesParser

TEMPLATE = [group(1, 2), group(2, 2), single(3), single(4), single(5), single(6)]
LONGER = [
    group(1, 3),
    single(2),
    group(3, 2, half_width=True),
    *[single(n) for n in range(4, 9)],
    group(9, 4, merge_number=False),
    single(10),
]

VARIANTS: dict[str, tuple[list[QuestionSpec], dict[str, Any]]] = {
    "範本": (TEMPLATE, {}),
    "表格平移": (TEMPLATE, {"shift_rows": 5, "shift_columns": 2}),
    "欄位順序調換並插入其他欄": (
        TEMPLATE,
        {"column_order": ("作答", "題號", "題目"), "extra_columns": [(0, "得分"), (2, "備註")]},
    ),
    "題目間插入空白列": (TEMPLATE, {"extra_blank_rows": 3}),
    "題數不同": (LONGER, {"shift_rows": 1}),
}


def _expected_shape(specs: list[QuestionSpec]) -> list[tuple[int, QuestionKind, int]]:
    return [
        (
            int(spec.number),
            QuestionKind.GROUP if spec.labels else QuestionKind.SINGLE,
            max(1, len(spec.labels)),
        )
        for spec in specs
    ]


@pytest.mark.parametrize("name", list(VARIANTS))
def test_sc_002_count_kind_and_blanks(name: str) -> None:
    specs, options = VARIANTS[name]
    questions = GuidedNotesParser().parse(build_guided_notes(specs, **options).grid)
    assert [(q.number, q.kind, q.blank_count()) for q in questions] == _expected_shape(specs)


@pytest.mark.parametrize("name", list(VARIANTS))
def test_sc_003_every_position_is_correct(name: str) -> None:
    specs, options = VARIANTS[name]
    sheet = build_guided_notes(specs, **options)
    questions = GuidedNotesParser().parse(sheet.grid)
    checked = 0
    for question in questions:
        for blank in question.blanks:
            assert blank.cell == sheet.expected_answer_cell(question.number, blank.label)
            assert blank.uses_fallback == sheet.expected_fallback(question.number, blank.label)
            checked += 1
    assert checked == sum(shape[2] for shape in _expected_shape(specs))
