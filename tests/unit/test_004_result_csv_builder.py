"""004 CSV builder：標準 CSV quoting、題目順序、題組答案格式與公式注入防護（FR-011、FR-012）。"""

from __future__ import annotations

import csv
import io
from dataclasses import replace
from typing import Any

import pytest
from support.export_helpers import prepare_export_scenario

from quiz_app.domain.buzz import BlankAnswer, QuestionResult, Submission
from quiz_app.services.result_csv_builder import ResultCsvBuilder, neutralize_formula
from quiz_app.services.result_export_service import ExportContext


def _rows(content: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(content, newline="")))


def test_004_csv_has_header_question_order_group_answers_and_unanswered_row(
    container: Any, clock: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)
    document = ResultCsvBuilder().build(
        ExportContext(scenario.activity, scenario.question_set, scenario.board.results())
    )

    assert document.filename == f"buzz-results-{scenario.activity.join_code}.csv"
    assert _rows(document.content) == [
        ["題號", "搶答成功組別", "答案"],
        ["1", "第一組", "CPU"],
        ["2", "第一組", "（1）CPU；（2）作業系統"],
        ["3", "", ""],
    ]


def _restore(cell: str) -> str:
    """CSV 讀回後的還原規則（research R-33）：開頭的一個 `'` 是防護前綴，去掉即為原始文字。"""
    return cell.removeprefix("'")


def _build_with_first_answer(container: Any, clock: Any, answer: str) -> str:
    scenario = prepare_export_scenario(container, clock)
    first = scenario.board.results()[0]
    assert first.winner is not None
    winner: Submission = replace(first.winner, answers=[BlankAnswer(None, answer)])
    results = [QuestionResult(first.question, winner), *scenario.board.results()[1:]]
    return (
        ResultCsvBuilder()
        .build(ExportContext(scenario.activity, scenario.question_set, results))
        .content
    )


@pytest.mark.parametrize(
    "original",
    [
        '逗號, 引號" 與\n換行',
        '=HYPERLINK("http://example.com","點我")',
        "+1+2",
        "-5",
        "@SUM(A1:A2)",
        "\t前置 Tab",
        "\r前置 CR",
        "'原本就以單引號開頭",
        "''兩個單引號",
    ],
    ids=["commas_quotes_newlines", "equals", "plus", "minus", "at", "tab", "cr", "quote", "quotes"],
)
def test_004_csv_round_trips_commas_quotes_newlines_and_formula_prefixes(
    container: Any, clock: Any, original: str
) -> None:
    content = _build_with_first_answer(container, clock, original)

    row = _rows(content)[1]
    assert row[:2] == ["1", "第一組"]
    assert _restore(row[2]) == original
    assert content.endswith("\r\n")


@pytest.mark.parametrize(
    "dangerous",
    ["=1+1", "+1", "-1", "@A1", "\tx", "\rx", "'x"],
    ids=["equals", "plus", "minus", "at", "tab", "cr", "quote"],
)
def test_004_csv_neutralizes_cells_starting_with_formula_triggers(dangerous: str) -> None:
    # review #3：以 = + - @、Tab、CR（以及 '）開頭的欄位加上前置 '，試算表軟體不會當成公式執行
    assert neutralize_formula(dangerous) == "'" + dangerous


@pytest.mark.parametrize("safe", ["CPU", "（1）=A1；（2）+1", "1-2", "a=b", ""])
def test_004_csv_keeps_cells_without_formula_triggers(safe: str) -> None:
    assert neutralize_formula(safe) == safe


def test_004_csv_neutralizes_group_name_and_single_answer(container: Any, clock: Any) -> None:
    scenario = prepare_export_scenario(container, clock)
    first = scenario.board.results()[0]
    assert first.winner is not None
    winner: Submission = replace(
        first.winner,
        group_name="@第一組",
        answers=[BlankAnswer(None, "=cmd|' /C calc'!A0")],
    )
    results = [QuestionResult(first.question, winner), *scenario.board.results()[1:]]

    content = (
        ResultCsvBuilder()
        .build(ExportContext(scenario.activity, scenario.question_set, results))
        .content
    )

    rows = _rows(content)
    assert rows[1] == ["1", "'@第一組", "'=cmd|' /C calc'!A0"]
    # 題組答案以「（1）」開頭，不需要前綴；只檢查欄位的第一個字元
    assert rows[2] == ["2", "第一組", "（1）CPU；（2）作業系統"]
