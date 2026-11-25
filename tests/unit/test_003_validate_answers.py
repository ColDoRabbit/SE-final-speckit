"""答案驗證單元測試（FR-007；AC-004、AC-015；data-model 驗證規則；tasks T007）。"""

from __future__ import annotations

import pytest

from quiz_app.domain.buzz import BlankAnswer, BuzzQuestion
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.questions import QuestionKind
from quiz_app.services.input_validator import InputValidator

SINGLE = BuzzQuestion(4, QuestionKind.SINGLE, [None])
GROUP = BuzzQuestion(1, QuestionKind.GROUP, [1, 2])


def _error(question: BuzzQuestion, answers: list[str]) -> DomainError:
    with pytest.raises(DomainError) as caught:
        InputValidator().validate_answers(question, answers)
    return caught.value


def _messages(error: DomainError) -> list[str]:
    return [detail.message for detail in error.details]


def test_003_single_answer_is_trimmed() -> None:
    assert InputValidator().validate_answers(SINGLE, ["  粒線體  "]) == [
        BlankAnswer(None, "粒線體")
    ]


def test_003_group_answers_follow_blank_labels() -> None:
    """中間的空白保留，只去除前後空白。"""
    assert InputValidator().validate_answers(GROUP, [" 葉 綠 體", "二氧化碳 "]) == [
        BlankAnswer(1, "葉 綠 體"),
        BlankAnswer(2, "二氧化碳"),
    ]


def test_003_group_with_one_blank_missing() -> None:
    """AC-004：題組只填一個子填空。"""
    error = _error(GROUP, ["葉綠體"])
    assert error.code == ErrorCode.INCOMPLETE_ANSWER
    assert _messages(error) == ["（2）尚未填寫"]
    assert error.details[0].field == "answers[1]"


def test_003_group_blank_only_whitespace() -> None:
    error = _error(GROUP, ["　 ", "二氧化碳"])
    assert error.code == ErrorCode.INCOMPLETE_ANSWER
    assert _messages(error) == ["（1）尚未填寫"]


def test_003_group_all_missing_lists_every_blank() -> None:
    error = _error(GROUP, [])
    assert _messages(error) == ["（1）尚未填寫", "（2）尚未填寫"]


@pytest.mark.parametrize("answers", [[], [""], ["   "]])
def test_003_single_empty(answers: list[str]) -> None:
    """AC-015：單題只有空白或沒有答案。"""
    error = _error(SINGLE, answers)
    assert error.code == ErrorCode.INCOMPLETE_ANSWER
    assert _messages(error) == ["請輸入答案"]


def test_003_too_many_answers() -> None:
    error = _error(GROUP, ["a", "b", "c"])
    assert error.code == ErrorCode.INVALID_ANSWER
    assert _messages(error) == ["這一題只有 2 個填空"]


def test_003_exactly_200_characters_passes() -> None:
    text = "字" * 200
    assert InputValidator().validate_answers(SINGLE, [f"  {text}  "]) == [BlankAnswer(None, text)]


def test_003_201_characters_is_invalid() -> None:
    """AC-015：去除前後空白後超過 200 字。"""
    single_error = _error(SINGLE, ["字" * 201])
    assert single_error.code == ErrorCode.INVALID_ANSWER
    assert _messages(single_error) == ["答案超過 200 字"]

    group_error = _error(GROUP, ["字" * 201, "ok"])
    assert _messages(group_error) == ["（1）超過 200 字"]


def test_003_invalid_lists_all_problems_together() -> None:
    error = _error(GROUP, ["字" * 201, "字" * 300, "多的"])
    assert error.code == ErrorCode.INVALID_ANSWER
    assert _messages(error) == ["這一題只有 2 個填空", "（1）超過 200 字", "（2）超過 200 字"]


def test_003_incomplete_is_reported_before_invalid() -> None:
    """contracts 檢查順序：未填寫（7）先於格式不符（8）。"""
    error = _error(GROUP, ["字" * 201, " "])
    assert error.code == ErrorCode.INCOMPLETE_ANSWER
    assert _messages(error) == ["（2）尚未填寫"]
