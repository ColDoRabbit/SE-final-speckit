"""004 CSV builder：標準 CSV quoting、題目順序與題組答案格式。"""

from __future__ import annotations

import csv
import io
from dataclasses import replace
from typing import Any

from support.export_helpers import prepare_export_scenario

from quiz_app.domain.buzz import BlankAnswer, QuestionResult, Submission
from quiz_app.services.result_csv_builder import ResultCsvBuilder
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


def test_004_csv_round_trips_commas_quotes_and_newlines(
    container: Any, clock: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)
    original = '逗號, 引號" 與\n換行'
    first = scenario.board.results()[0]
    assert first.winner is not None
    winner: Submission = replace(first.winner, answers=[BlankAnswer(None, original)])
    results = [QuestionResult(first.question, winner), *scenario.board.results()[1:]]

    content = ResultCsvBuilder().build(
        ExportContext(scenario.activity, scenario.question_set, results)
    ).content

    assert _rows(content)[1] == ["1", "第一組", original]
    assert content.endswith("\r\n")
