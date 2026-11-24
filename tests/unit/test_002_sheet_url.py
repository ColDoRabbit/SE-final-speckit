"""SheetUrl.parse 單元測試（FR-004、FR-006；AC-004；research R-16）。"""

from __future__ import annotations

import pytest

from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.questions import SheetUrl

SHEET_ID = "1FakeSpreadsheetId0123456789abcdefghijklmnop"
BASE = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}"


@pytest.mark.parametrize(
    ("url", "worksheet_id"),
    [
        (f"{BASE}/edit", None),
        (f"{BASE}", None),
        (f"{BASE}/edit#gid=0", 0),
        (f"{BASE}/edit?gid=123#gid=123", 123),
        (f"{BASE}/htmlview?gid=5", 5),
        (f"{BASE}/edit?usp=sharing&gid=42", 42),
        (f"  {BASE}/edit#gid=7  ", 7),
        (f"{BASE}/edit?gid=1#gid=2", 2),  # 以 # 後面的為準
    ],
)
def test_accepts_google_sheets_urls(url: str, worksheet_id: int | None) -> None:
    parsed = SheetUrl.parse(url)
    assert parsed.spreadsheet_id == SHEET_ID
    assert parsed.worksheet_id == worksheet_id
    assert parsed.url == url.strip()


@pytest.mark.parametrize(
    "url",
    [
        "",
        "   ",
        "https://example.com",
        "not a url",
        f"http://docs.google.com/spreadsheets/d/{SHEET_ID}/edit",
        f"https://docs.google.com/document/d/{SHEET_ID}/edit",
        "https://docs.google.com/spreadsheets/d/e/2PACX-1vQabcdefghijklmnopqrstuvwxyz/pubhtml",
        "https://docs.google.com/spreadsheets/d/short/edit",
        f"https://evil.example.com/spreadsheets/d/{SHEET_ID}/edit",
        f"{BASE}/edit#gid=abc",
        f"{BASE}/edit#gid=-1",
    ],
)
def test_rejects_other_urls(url: str) -> None:
    with pytest.raises(DomainError) as caught:
        SheetUrl.parse(url)
    error = caught.value
    assert error.code is ErrorCode.INVALID_SHEET_URL
    assert error.message == "請輸入 Google 試算表網址。"
    assert len(error.details) == 1
    assert error.details[0].field == "sheet_url"
    assert "https://docs.google.com/spreadsheets/d/" in error.details[0].message
