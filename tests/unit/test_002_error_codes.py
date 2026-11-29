"""子功能 002 錯誤碼單元測試（FR-002、FR-004 ~ FR-006、FR-008、FR-010、FR-012、FR-013）。

依憲章原則 I，訊息需說明問題與修正方式。

HTTP 狀態與 message 直接從 contracts/http-api.md 的錯誤碼表讀取比對，確保兩者逐字相同。
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from quiz_app.domain.errors import DomainError, ErrorCode

CONTRACT = (
    Path(__file__).resolve().parents[2]
    / "specs"
    / "002-guided-notes-import"
    / "contracts"
    / "http-api.md"
)
_ROW = re.compile(r"^\| `([A-Z_]+)` \| (\d{3}) \| ([^|]+?) \|")

NEW_CODES = (
    "INVALID_SHEET_URL",
    "GOOGLE_NOT_CONFIGURED",
    "SHEET_NOT_FOUND",
    "WORKSHEET_NOT_FOUND",
    "SHEET_ACCESS_DENIED",
    "SHEET_UNAVAILABLE",
    "HEADER_NOT_FOUND",
    "NO_QUESTIONS",
    "DUPLICATE_QUESTION_NUMBER",
    "INVALID_BLANK_LABELS",
    "NO_CURRENT_ACTIVITY",
    "ACTIVITY_NOT_PREPARING",
    "ACTIVITY_CHANGED",
)
EXISTING_001_CODES = (
    "UNAUTHENTICATED",
    "FORBIDDEN",
    "WRONG_PASSCODE",
    "PASSCODE_NOT_CONFIGURED",
    "INVALID_REQUEST",
    "INVALID_GROUPS",
    "CONFIRM_END_REQUIRED",
    "INVALID_JOIN_CODE",
    "ACTIVITY_NOT_FOUND",
    "ACTIVITY_ENDED",
    "GROUP_REQUIRED",
    "GROUP_NOT_FOUND",
    "INVALID_NICKNAME",
    "GROUP_LOCKED",
    "INTERNAL_ERROR",
    "UNKNOWN_MESSAGE",
)


def _contract_table() -> dict[str, tuple[int, str]]:
    table: dict[str, tuple[int, str]] = {}
    for line in CONTRACT.read_text(encoding="utf-8").splitlines():
        match = _ROW.match(line)
        if match:
            table[match.group(1)] = (int(match.group(2)), match.group(3).strip())
    return table


def test_contract_lists_exactly_the_new_codes() -> None:
    assert set(_contract_table()) == set(NEW_CODES)


@pytest.mark.parametrize("code", NEW_CODES)
def test_status_and_message_match_contract(code: str) -> None:
    expected_status, expected_message = _contract_table()[code]
    error = DomainError.of(ErrorCode(code))
    assert error.http_status == expected_status
    assert error.message == expected_message
    assert error.details == []


@pytest.mark.parametrize("code", EXISTING_001_CODES)
def test_001_codes_are_kept(code: str) -> None:
    assert ErrorCode(code).value == code
    DomainError.of(ErrorCode(code))  # 仍可查表建立


# 子功能 003 新增的錯誤碼數量（逐一檢查見 test_003_error_codes.py）。
CODES_ADDED_BY_003 = 11  # 2026-11-29 移除 QUESTION_ALREADY_TAKEN（003 research R-37）
CODES_ADDED_BY_004 = 3


def test_total_number_of_codes() -> None:
    """001～004 的錯誤碼總數。"""
    assert len(ErrorCode) == (
        len(NEW_CODES) + len(EXISTING_001_CODES) + CODES_ADDED_BY_003 + CODES_ADDED_BY_004
    )
