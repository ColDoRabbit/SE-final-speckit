"""GoogleSheetsGateway 單元測試（FR-005 ~ FR-007、FR-011；research R-12、R-13、R-17）。

以注入的假憑證與假 HTTP session 測試請求內容、GridRange 轉換與錯誤對應；不連線 Google、不讀取
真實金鑰（憲章原則 II、III）。
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import pytest
import requests

from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.questions import CellPosition, CellRange, CellWrite, SheetSource, SheetUrl
from quiz_app.infra.settings import Settings
from quiz_app.integrations.google_sheets_gateway import GoogleSheetsGateway

SHEET_ID = "1FakeSpreadsheetId0123456789abcdefghijklmnop"
EMAIL = "quiz-app@example-project.iam.gserviceaccount.com"
SECRET_MARKER = "FAKE-PRIVATE-KEY-MARKER"
META_FIELDS = (
    "properties.title,"
    "sheets(properties(sheetId,title,index,gridProperties(rowCount,columnCount)),merges)"
)


class _Clock:
    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


class _Credentials:
    service_account_email = EMAIL


class _Response:
    def __init__(self, status_code: int, payload: Any = None) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self) -> Any:
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


def _sheet(
    sheet_id: int, title: str, index: int, rows: int = 30, columns: int = 6
) -> dict[str, Any]:
    return {
        "properties": {
            "sheetId": sheet_id,
            "title": title,
            "index": index,
            "gridProperties": {"rowCount": rows, "columnCount": columns},
        }
    }


class _Session:
    """依網址回傳預設回應；記錄所有請求。"""

    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.timeouts: list[Any] = []
        self.clock: _Clock | None = None
        self.seconds_per_call = 0.0
        self.posts: list[tuple[str, Any]] = []
        self.post_result: _Response | Exception = _Response(200, {"totalUpdatedCells": 1})
        self.meta: _Response | Exception = _Response(
            200, {"properties": {"title": "第三章"}, "sheets": [_sheet(0, "學習單", 0)]}
        )
        self.values: _Response | Exception = _Response(200, {"values": [["題號", "題目", "作答"]]})
        self.drive: _Response | Exception = _Response(
            200, {"capabilities": {"canModifyContent": True}}
        )

    def post(self, url: str, json: Any = None, timeout: Any = None) -> Any:
        self.posts.append((url, json))
        if isinstance(self.post_result, Exception):
            raise self.post_result
        return self.post_result

    def get(self, url: str, params: dict[str, Any] | None = None, timeout: Any = None) -> Any:
        self.calls.append((url, dict(params or {})))
        self.timeouts.append(timeout)
        if self.clock is not None:
            self.clock.now += self.seconds_per_call
        if "drive/v3" in url:
            result = self.drive
        elif "/values/" in url:
            result = self.values
        else:
            result = self.meta
        if isinstance(result, Exception):
            raise result
        return result


class _Harness:
    def __init__(self, tmp_path: Path) -> None:
        self.key_file = tmp_path / "outside-repo" / "key.json"
        self.key_file.parent.mkdir()
        self.key_file.write_text("{}", encoding="utf-8")
        self.session = _Session()
        self.clock = _Clock()
        self.session.clock = self.clock
        self.loads = 0
        settings = Settings(_env_file=None, google_service_account_file=self.key_file)  # type: ignore[call-arg]
        self.gateway = GoogleSheetsGateway(
            settings,
            credentials_loader=self._load,
            session_factory=lambda credentials: self.session,
            monotonic=self.clock,
        )

    def _load(self, path: Path) -> Any:
        self.loads += 1
        return _Credentials()

    def fetch(self, gid: int | None = None) -> Any:
        url = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit"
        return asyncio.run(self.gateway.fetch_worksheet(SheetUrl(url, SHEET_ID, gid)))

    def error(self, gid: int | None = None) -> DomainError:
        with pytest.raises(DomainError) as caught:
            self.fetch(gid)
        return caught.value


@pytest.fixture
def harness(tmp_path: Path) -> _Harness:
    return _Harness(tmp_path)


# ---------- 憑證（FR-005；R-13） ----------


def _gateway_without_loader(path: Path | None) -> GoogleSheetsGateway:
    settings = Settings(_env_file=None, google_service_account_file=path)  # type: ignore[call-arg]
    return GoogleSheetsGateway(settings)


def _assert_not_configured(action: Any, hidden: list[str]) -> None:
    with pytest.raises(DomainError) as caught:
        action()
    error = caught.value
    assert error.code is ErrorCode.GOOGLE_NOT_CONFIGURED
    assert error.details == []
    for text in hidden:
        assert text not in error.message


def test_unset_key_file_is_not_configured() -> None:
    gateway = _gateway_without_loader(None)
    url = SheetUrl("u", SHEET_ID, None)
    _assert_not_configured(lambda: asyncio.run(gateway.fetch_worksheet(url)), [])
    _assert_not_configured(gateway.service_account_email, [])


def test_missing_key_file_is_not_configured(tmp_path: Path) -> None:
    path = tmp_path / "missing.json"
    gateway = _gateway_without_loader(path)
    _assert_not_configured(gateway.service_account_email, [str(path)])


def test_invalid_key_file_is_not_configured(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    path = tmp_path / "key.json"
    path.write_text(
        '{"type": "service_account", "private_key": "' + SECRET_MARKER + '"}', encoding="utf-8"
    )
    gateway = _gateway_without_loader(path)
    with caplog.at_level(logging.DEBUG):
        _assert_not_configured(gateway.service_account_email, [str(path), SECRET_MARKER])
    assert SECRET_MARKER not in caplog.text
    assert str(path) not in caplog.text


def test_credentials_are_loaded_once(harness: _Harness) -> None:
    assert harness.loads == 0  # 建立時不載入（lazy）
    harness.fetch()
    harness.fetch()
    assert harness.gateway.service_account_email() == EMAIL
    assert harness.loads == 1


# ---------- 請求內容與工作表選擇（FR-006；R-12、R-16） ----------


def test_metadata_request_fields(harness: _Harness) -> None:
    harness.fetch()
    url, params = harness.session.calls[0]
    assert url == f"https://sheets.googleapis.com/v4/spreadsheets/{SHEET_ID}"
    assert params == {"fields": META_FIELDS}


def test_values_request_uses_explicit_range(harness: _Harness) -> None:
    harness.fetch()
    url, params = harness.session.calls[1]
    prefix = f"https://sheets.googleapis.com/v4/spreadsheets/{SHEET_ID}/values/"
    assert url.startswith(prefix)
    assert unquote(url[len(prefix) :]) == "'學習單'!A1:F30"
    assert params == {"valueRenderOption": "FORMATTED_VALUE", "majorDimension": "ROWS"}


def test_quote_in_title_is_escaped(harness: _Harness) -> None:
    harness.session.meta = _Response(
        200, {"properties": {"title": "x"}, "sheets": [_sheet(0, "Ann's 表", 0, 10, 28)]}
    )
    harness.fetch()
    url, _ = harness.session.calls[1]
    assert unquote(url.rsplit("/values/", 1)[1]) == "'Ann''s 表'!A1:AB10"


def test_drive_request(harness: _Harness) -> None:
    harness.fetch()
    url, params = harness.session.calls[2]
    assert url == f"https://www.googleapis.com/drive/v3/files/{SHEET_ID}"
    assert params == {"fields": "capabilities(canModifyContent)", "supportsAllDrives": "true"}


def _two_sheets(harness: _Harness) -> None:
    harness.session.meta = _Response(
        200,
        {
            "properties": {"title": "第三章"},
            "sheets": [_sheet(987, "第二章", 1), _sheet(0, "第一章", 0)],
        },
    )


def test_gid_selects_worksheet(harness: _Harness) -> None:
    _two_sheets(harness)
    snapshot = harness.fetch(987)
    assert snapshot.source.worksheet_id == 987
    assert snapshot.source.worksheet_title == "第二章"
    assert snapshot.source.spreadsheet_title == "第三章"
    assert snapshot.source.spreadsheet_id == SHEET_ID


def test_without_gid_reads_first_worksheet(harness: _Harness) -> None:
    _two_sheets(harness)
    assert harness.fetch().source.worksheet_title == "第一章"


def test_unknown_gid_is_worksheet_not_found(harness: _Harness) -> None:
    assert harness.error(5).code is ErrorCode.WORKSHEET_NOT_FOUND
    assert len(harness.session.calls) == 1  # 不再讀取內容


# ---------- 內容轉換（FR-011；R-12） ----------


def test_values_and_merges_are_converted(harness: _Harness) -> None:
    harness.session.meta = _Response(
        200,
        {
            "properties": {"title": "第三章"},
            "sheets": [
                {
                    **_sheet(0, "學習單", 0, rows=30, columns=5),
                    "merges": [
                        {
                            "sheetId": 0,
                            "startRowIndex": 2,
                            "endRowIndex": 4,
                            "startColumnIndex": 1,
                            "endColumnIndex": 3,
                        },
                        {"sheetId": 0, "endRowIndex": 1, "startColumnIndex": 0},
                    ],
                }
            ],
        },
    )
    harness.session.values = _Response(200, {"values": [["題號", "題目", "作答"], [], ["1", 2]]})
    snapshot = harness.fetch()
    assert snapshot.grid.rows == [["題號", "題目", "作答"], [], ["1", "2"]]
    assert snapshot.grid.merges == [CellRange(3, 2, 4, 3), CellRange(1, 1, 1, 5)]
    assert snapshot.grid.sheet_column_count == 5


def test_empty_values(harness: _Harness) -> None:
    harness.session.values = _Response(200, {"range": "'學習單'!A1:F30"})
    assert harness.fetch().grid.rows == []


@pytest.mark.parametrize(("can_modify", "expected"), [(True, True), (False, False)])
def test_writable_from_drive(harness: _Harness, can_modify: bool, expected: bool) -> None:
    harness.session.drive = _Response(200, {"capabilities": {"canModifyContent": can_modify}})
    assert harness.fetch().writable is expected


@pytest.mark.parametrize(
    "failure", [_Response(403, {"error": {}}), requests.ConnectionError("boom")]
)
def test_drive_failure_means_not_writable(harness: _Harness, failure: Any) -> None:
    harness.session.drive = failure
    assert harness.fetch().writable is False


# ---------- 錯誤對應（R-17） ----------


def test_404_is_sheet_not_found(harness: _Harness) -> None:
    harness.session.meta = _Response(404, {"error": {}})
    error = harness.error()
    assert error.code is ErrorCode.SHEET_NOT_FOUND
    assert error.details == []


def test_400_is_sheet_not_found_with_hint(harness: _Harness) -> None:
    harness.session.meta = _Response(400, {"error": {}})
    error = harness.error()
    assert error.code is ErrorCode.SHEET_NOT_FOUND
    assert "Google 試算表" in error.details[0].message


def test_403_lists_service_account(harness: _Harness) -> None:
    harness.session.meta = _Response(403, {"error": {}})
    error = harness.error()
    assert error.code is ErrorCode.SHEET_ACCESS_DENIED
    assert EMAIL in error.details[0].message
    assert "檢視者" in error.details[0].message


@pytest.mark.parametrize(
    "failure",
    [
        _Response(429, {"error": {}}),
        _Response(500, {"error": {}}),
        _Response(200, None),  # 回應不是 JSON
        requests.Timeout("slow"),
        requests.ConnectionError("down"),
    ],
)
def test_unavailable(harness: _Harness, failure: Any) -> None:
    harness.session.meta = failure
    assert harness.error().code is ErrorCode.SHEET_UNAVAILABLE


def test_values_failure_is_unavailable(harness: _Harness) -> None:
    harness.session.values = _Response(500, {"error": {}})
    assert harness.error().code is ErrorCode.SHEET_UNAVAILABLE


def test_401_means_credentials_rejected(harness: _Harness) -> None:
    harness.session.meta = _Response(401, {"error": {}})
    assert harness.error().code is ErrorCode.GOOGLE_NOT_CONFIGURED


def test_refresh_error_means_credentials_rejected(harness: _Harness) -> None:
    from google.auth.exceptions import RefreshError

    harness.session.meta = RefreshError("invalid_grant: " + SECRET_MARKER)
    error = harness.error()
    assert error.code is ErrorCode.GOOGLE_NOT_CONFIGURED
    assert SECRET_MARKER not in error.message


def test_errors_do_not_log_secrets(harness: _Harness, caplog: pytest.LogCaptureFixture) -> None:
    harness.session.meta = requests.ConnectionError("token=" + SECRET_MARKER)
    with caplog.at_level(logging.DEBUG):
        harness.error()
    assert SECRET_MARKER not in caplog.text


# ---------- write_cells（預留給匯出子功能；research R-14） ----------

SOURCE = SheetSource(
    url=f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/edit#gid=7",
    spreadsheet_id=SHEET_ID,
    spreadsheet_title="第三章",
    worksheet_id=7,
    worksheet_title="Ann's 學習單",
)


def _write(harness: _Harness, writes: list[CellWrite]) -> None:
    asyncio.run(harness.gateway.write_cells(SOURCE, writes))


def test_write_cells_sends_batch_update(harness: _Harness) -> None:
    _write(
        harness,
        [
            CellWrite(CellPosition(5, 4), "葉綠體"),
            CellWrite(CellPosition(6, 3), "（2）二氧化碳"),
        ],
    )
    assert len(harness.session.posts) == 1
    url, body = harness.session.posts[0]
    assert url == f"https://sheets.googleapis.com/v4/spreadsheets/{SHEET_ID}/values:batchUpdate"
    assert body == {
        "valueInputOption": "RAW",
        "data": [
            {"range": "'Ann''s 學習單'!D5", "values": [["葉綠體"]]},
            {"range": "'Ann''s 學習單'!C6", "values": [["（2）二氧化碳"]]},
        ],
    }


def test_write_cells_without_writes_sends_nothing(harness: _Harness) -> None:
    _write(harness, [])
    assert harness.session.posts == []
    assert harness.loads == 0  # 沒有要寫的內容時也不載入憑證


def test_write_cells_permission_denied(harness: _Harness) -> None:
    harness.session.post_result = _Response(403, {"error": {}})
    with pytest.raises(DomainError) as caught:
        _write(harness, [CellWrite(CellPosition(1, 1), "x")])
    assert caught.value.code is ErrorCode.SHEET_WRITE_DENIED
    assert EMAIL in caught.value.details[0].message
    assert "編輯者" in caught.value.details[0].message


@pytest.mark.parametrize("failure", [_Response(500, {"error": {}}), requests.Timeout("slow")])
def test_write_cells_unavailable(harness: _Harness, failure: Any) -> None:
    harness.session.post_result = failure
    with pytest.raises(DomainError) as caught:
        _write(harness, [CellWrite(CellPosition(1, 1), "x")])
    assert caught.value.code is ErrorCode.SHEET_WRITE_UNAVAILABLE


def test_read_permission_and_unavailable_errors_keep_existing_codes(harness: _Harness) -> None:
    harness.session.meta = _Response(403, {"error": {}})
    assert harness.error().code is ErrorCode.SHEET_ACCESS_DENIED

    harness.session.meta = requests.Timeout("slow")
    assert harness.error().code is ErrorCode.SHEET_UNAVAILABLE


def test_write_cells_not_configured(tmp_path: Path) -> None:
    gateway = _gateway_without_loader(None)
    with pytest.raises(DomainError) as caught:
        asyncio.run(gateway.write_cells(SOURCE, [CellWrite(CellPosition(1, 1), "x")]))
    assert caught.value.code is ErrorCode.GOOGLE_NOT_CONFIGURED


# ---------- 總逾時：3 個請求共用 10 秒（SC-001；research R-12） ----------


def test_requests_share_ten_second_budget(harness: _Harness) -> None:
    harness.session.seconds_per_call = 3.0
    harness.fetch()
    assert harness.session.timeouts == [(5.0, 10.0), (5.0, 7.0), (4.0, 4.0)]


def test_budget_exhausted_before_values_is_unavailable(harness: _Harness) -> None:
    harness.session.seconds_per_call = 10.5
    assert harness.error().code is ErrorCode.SHEET_UNAVAILABLE
    assert len(harness.session.calls) == 1  # 不再送出讀取內容的請求


def test_budget_exhausted_before_drive_means_not_writable(harness: _Harness) -> None:
    harness.session.seconds_per_call = 5.0
    snapshot = harness.fetch()
    assert snapshot.writable is False
    assert len(harness.session.calls) == 2  # 沒有時間查詢 Drive 權限，不阻擋匯入
