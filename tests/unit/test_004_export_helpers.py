"""004 Setup：匯出測試工廠本身必須建立一致資料（FR-003、FR-004）。"""

from __future__ import annotations

from typing import Any

from support.export_helpers import prepare_export_scenario


def test_004_export_helper_keeps_activity_positions_and_labels_aligned(
    container: Any, clock: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)

    assert scenario.question_set.activity_id == scenario.activity.activity_id
    assert scenario.board.activity_id == scenario.activity.activity_id
    assert [question.number for question in scenario.question_set.questions] == [1, 2, 3]
    assert [blank.cell.to_a1() for blank in scenario.question_set.questions[1].blanks] == [
        "AB10",
        "AB11",
    ]
    winner = scenario.board.winner_of(2)
    assert winner is not None
    assert [answer.label for answer in winner.answers] == [1, 2]
