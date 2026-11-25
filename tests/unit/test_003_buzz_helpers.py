"""測試輔助本身的測試（tasks T004）。

確保可見性測試所用的掃描方法與測試資料可信（research R-25）。
"""

from __future__ import annotations

from typing import Any

from support.buzz_helpers import find_answer_leaks, prepare_activity
from support.guided_notes_builder import single

from quiz_app.domain.enums import ActivityStatus
from quiz_app.domain.questions import QuestionKind


def test_003_find_answer_leaks_reports_answer_keys_and_markers() -> None:
    data = {
        "questions": [
            {"number": 1, "winner_group_name": "第一組"},
            {"number": 2, "winner": {"answers": [{"label": None, "text": "X"}]}},
        ],
        "note": "含 MARKER-1 的文字",
    }
    leaks = find_answer_leaks(data, ["MARKER-1"])
    assert "$.questions[1].winner.answers" in leaks
    assert "$.questions[1].winner.answers[0].text" in leaks
    assert "$.note" in leaks
    assert not any(path.startswith("$.questions[0]") for path in leaks)


def test_003_find_answer_leaks_is_empty_for_clean_data() -> None:
    clean = {"questions": [{"number": 1, "blank_labels": [1, 2], "taken": False}]}
    assert find_answer_leaks(clean, ["MARKER"]) == []


def test_003_find_answer_leaks_checks_dict_keys_for_markers() -> None:
    assert find_answer_leaks({"MARKER-key": 1}, ["MARKER"]) == ["$.MARKER-key<key>"]


def test_003_prepare_activity_defaults(container: Any, clock: Any) -> None:
    activity = prepare_activity(container, clock)
    assert activity.status == ActivityStatus.PREPARING
    assert [g.name for g in activity.groups] == ["第一組", "第二組", "第三組"]
    question_set = container.question_repository.find_by_activity(activity.activity_id)
    assert [q.number for q in question_set.questions] == [1, 2, 3, 4, 5, 6]
    assert [q.kind for q in question_set.questions[:3]] == [
        QuestionKind.GROUP,
        QuestionKind.GROUP,
        QuestionKind.SINGLE,
    ]
    assert [b.label for b in question_set.questions[0].blanks] == [1, 2]


def test_003_prepare_activity_custom(container: Any, clock: Any) -> None:
    groups = [f"第{n}組" for n in range(1, 7)]
    activity = prepare_activity(container, clock, [single(n) for n in range(1, 21)], groups=groups)
    question_set = container.question_repository.find_by_activity(activity.activity_id)
    assert len(question_set.questions) == 20
    assert len(activity.groups) == 6
    second = prepare_activity(container, clock)
    assert second.join_code != activity.join_code
