"""子功能 003 錯誤碼單元測試（FR-019；憲章原則 I；research R-28）。

HTTP 狀態與 message 直接從 specs/003-buzz-realtime-sync/contracts/http-api.md 的錯誤碼表讀取比對，
確保兩者逐字相同；每個訊息都要說明發生什麼問題與可以如何修正。
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from quiz_app.domain.errors import DomainError, ErrorCode

CONTRACT = (
    Path(__file__).resolve().parents[2]
    / "specs"
    / "003-buzz-realtime-sync"
    / "contracts"
    / "http-api.md"
)
_ROW = re.compile(r"^\| `([A-Z_]+)` \| (\d{3}) \| ([^|]+?) \|")

NEW_CODES = (
    "QUESTIONS_NOT_IMPORTED",
    "BUZZ_ALREADY_STARTED",
    "ACTIVITY_NOT_IN_PROGRESS",
    "NOT_IN_GROUP",
    "BUZZ_NOT_STARTED",
    "BUZZ_ENDED",
    "QUESTION_NOT_FOUND",
    "INCOMPLETE_ANSWER",
    "INVALID_ANSWER",
    "ALREADY_SUBMITTED",
    "RESULTS_NOT_AVAILABLE",
)
# 001、002 既有的錯誤碼（抽樣兩個子功能的代表，完整清單由 test_002_error_codes.py 檢查）。
EXISTING_CODES = (
    "UNAUTHENTICATED",
    "FORBIDDEN",
    "INVALID_REQUEST",
    "INTERNAL_ERROR",
    "UNKNOWN_MESSAGE",
    "NO_CURRENT_ACTIVITY",
    "ACTIVITY_NOT_PREPARING",
    "HEADER_NOT_FOUND",
)


def _contract_table() -> dict[str, tuple[int, str]]:
    table: dict[str, tuple[int, str]] = {}
    for line in CONTRACT.read_text(encoding="utf-8").splitlines():
        match = _ROW.match(line)
        if match:
            table[match.group(1)] = (int(match.group(2)), match.group(3).strip())
    return table


def test_003_contract_lists_exactly_the_new_codes() -> None:
    assert set(_contract_table()) == set(NEW_CODES)
    assert len(NEW_CODES) == 11


def test_003_question_already_taken_is_removed() -> None:
    """research R-37（2026-11-29）：已被搶答的題目照常接受，不再有這個錯誤碼。"""
    assert "QUESTION_ALREADY_TAKEN" not in {code.value for code in ErrorCode}


def test_003_already_submitted_message_mentions_own_group_only() -> None:
    """spec FR-009、FR-011：只說明本組已送出，不提及其他組。"""
    error = DomainError.of(ErrorCode.ALREADY_SUBMITTED)
    assert error.http_status == 409
    assert error.message == "本組已送出這一題，答案不能修改；請選擇其他題目作答。"


@pytest.mark.parametrize("code", NEW_CODES)
def test_003_status_and_message_match_contract(code: str) -> None:
    expected_status, expected_message = _contract_table()[code]
    error = DomainError.of(ErrorCode(code))
    assert error.http_status == expected_status
    assert error.message == expected_message
    assert error.details == []


@pytest.mark.parametrize("code", NEW_CODES)
def test_003_message_explains_how_to_fix(code: str) -> None:
    """憲章原則 I：訊息說明修正方式（「請…」、「…才能…」或「必須…」），且以句號結尾。"""
    message = DomainError.of(ErrorCode(code)).message
    assert message.endswith("。")
    assert any(word in message for word in ("請", "才能", "必須")), message


@pytest.mark.parametrize("code", EXISTING_CODES)
def test_003_existing_codes_are_kept(code: str) -> None:
    assert ErrorCode(code).value == code
    DomainError.of(ErrorCode(code))
