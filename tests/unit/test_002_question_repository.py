"""QuestionRepository 單元測試（FR-014、FR-016）。"""

from __future__ import annotations

from datetime import UTC, datetime

from quiz_app.domain.questions import (
    Blank,
    CellPosition,
    Question,
    QuestionKind,
    QuestionSet,
    SheetSource,
)
from quiz_app.repositories.question_repository import QuestionRepository

SOURCE = SheetSource("https://example.invalid", "abc", "學習單", 0, "工作表1")


def _question_set(activity_id: str, count: int) -> QuestionSet:
    questions = [
        Question(n, QuestionKind.SINGLE, [Blank(None, CellPosition(n + 3, 3), False)])
        for n in range(1, count + 1)
    ]
    return QuestionSet(
        activity_id, SOURCE, questions, datetime(2026, 11, 24, tzinfo=UTC), True, None
    )


def test_save_and_find() -> None:
    repository = QuestionRepository()
    question_set = _question_set("a", 6)
    repository.save(question_set)
    assert repository.find_by_activity("a") is question_set


def test_save_again_replaces_whole_set() -> None:
    repository = QuestionRepository()
    repository.save(_question_set("a", 6))
    replacement = _question_set("a", 4)
    repository.save(replacement)
    found = repository.find_by_activity("a")
    assert found is replacement
    assert found is not None and len(found.questions) == 4


def test_activities_are_independent() -> None:
    repository = QuestionRepository()
    first = _question_set("a", 6)
    repository.save(first)
    repository.save(_question_set("b", 2))
    assert repository.find_by_activity("a") is first


def test_unknown_activity_returns_none() -> None:
    assert QuestionRepository().find_by_activity("missing") is None
