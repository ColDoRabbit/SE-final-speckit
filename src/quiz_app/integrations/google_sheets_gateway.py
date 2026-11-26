"""GoogleSheetsGateway：以服務帳戶讀取老師的線上學習單（FR-005 ~ FR-007）。

依 research R-12、R-13、R-17：

- 憑證在第一次使用時才從 `GOOGLE_SERVICE_ACCOUNT_FILE` 載入（lazy），
  伺服器沒有 Google 設定時仍可啟動。
- 每次讀取呼叫 3 個 REST 端點：試算表中繼資料（工作表、合併儲存格、欄列數）、儲存格顯示文字、
  Drive 的 `canModifyContent`。同步的 HTTP 呼叫以 `asyncio.to_thread` 執行，不阻塞事件迴圈。
- 錯誤一律轉為 `DomainError`；log 只記錄狀態碼與錯誤碼，不記錄憑證、權杖、檔案路徑或回應內容
  （憲章原則 II）。
"""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol
from urllib.parse import quote

import requests
from google.auth.exceptions import GoogleAuthError, RefreshError, TransportError
from google.auth.transport.requests import AuthorizedSession
from google.oauth2 import service_account

from quiz_app.domain.errors import DomainError, ErrorCode, ValidationError
from quiz_app.domain.questions import (
    CellPosition,
    CellRange,
    CellWrite,
    SheetGrid,
    SheetSource,
    SheetUrl,
    WorksheetSnapshot,
)
from quiz_app.infra.settings import Settings

logger = logging.getLogger(__name__)

SCOPES = (
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive.metadata.readonly",
)
SHEETS_API = "https://sheets.googleapis.com/v4/spreadsheets"
DRIVE_API = "https://www.googleapis.com/drive/v3/files"
META_FIELDS = (
    "properties.title,"
    "sheets(properties(sheetId,title,index,gridProperties(rowCount,columnCount)),merges)"
)
# 一次讀取的 3 個請求共用 10 秒總時限（SC-001）；每個請求的連線逾時最多 5 秒，讀取逾時為剩餘時間。
TOTAL_TIMEOUT_SECONDS = 10.0
CONNECT_TIMEOUT_SECONDS = 5.0


class _ServiceAccountCredentials(Protocol):
    @property
    def service_account_email(self) -> str: ...


class _HttpResponse(Protocol):
    status_code: int

    def json(self) -> Any: ...


class _HttpSession(Protocol):
    def get(
        self, url: str, *, params: dict[str, str] | None = ..., timeout: Any = ...
    ) -> _HttpResponse: ...

    def post(self, url: str, *, json: Any = ..., timeout: Any = ...) -> _HttpResponse: ...


class GoogleSheetsGateway:
    """GuidedNotesGateway 的 Google 實作；測試可注入 `credentials_loader` 與 `session_factory`。"""

    def __init__(
        self,
        settings: Settings,
        *,
        credentials_loader: Callable[[Path], _ServiceAccountCredentials] | None = None,
        session_factory: Callable[[_ServiceAccountCredentials], _HttpSession] | None = None,
        monotonic: Callable[[], float] | None = None,
    ) -> None:
        self._key_file = settings.google_service_account_file
        self._load_credentials = credentials_loader or GoogleSheetsGateway._load_service_account
        self._make_session = session_factory or GoogleSheetsGateway._authorized_session
        self._credentials: _ServiceAccountCredentials | None = None
        self._session: _HttpSession | None = None
        self._monotonic = monotonic or time.monotonic

    def service_account_email(self) -> str:
        """應分享試算表的服務帳戶 email（憑證檔的 client_email）。"""
        return str(self._ensure_credentials().service_account_email)

    async def fetch_worksheet(self, sheet_url: SheetUrl) -> WorksheetSnapshot:
        """讀取網址所指的工作表；沒有 gid 時讀第一個工作表（FR-006）。"""
        session = self._ensure_session()
        email = self.service_account_email()
        return await asyncio.to_thread(self._fetch, session, sheet_url, email)

    async def write_cells(self, source: SheetSource, writes: list[CellWrite]) -> None:
        """把文字寫入指定儲存格（預留給後續匯出子功能；本子功能沒有畫面或 API 呼叫它）。

        以 `values:batchUpdate`（`valueInputOption=RAW`）一次寫入；沒有內容時不送出請求。
        """
        if not writes:
            return
        session = self._ensure_session()
        email = self.service_account_email()
        await asyncio.to_thread(self._write, session, source, writes, email)

    # ---------- 憑證 ----------

    @staticmethod
    def _load_service_account(path: Path) -> _ServiceAccountCredentials:
        credentials: _ServiceAccountCredentials = (
            service_account.Credentials.from_service_account_file(str(path), scopes=list(SCOPES))  # type: ignore[no-untyped-call]
        )
        return credentials

    @staticmethod
    def _authorized_session(credentials: _ServiceAccountCredentials) -> _HttpSession:
        # 取得存取權杖的請求也要有時限，否則網路異常時會無限等待（預設 refresh_timeout=None）。
        session: _HttpSession = AuthorizedSession(  # type: ignore[no-untyped-call]
            credentials, refresh_timeout=CONNECT_TIMEOUT_SECONDS
        )
        return session

    def _ensure_credentials(self) -> _ServiceAccountCredentials:
        if self._credentials is not None:
            return self._credentials
        if self._key_file is None or not self._key_file.is_file():
            logger.warning("未設定 Google 服務帳戶金鑰或檔案不存在，無法匯入題目")
            raise DomainError.of(ErrorCode.GOOGLE_NOT_CONFIGURED)
        try:
            self._credentials = self._load_credentials(self._key_file)
        except Exception as error:  # 金鑰格式錯誤等；只記錄例外類型，不記錄內容
            logger.warning("Google 服務帳戶金鑰無法載入（%s）", type(error).__name__)
            raise DomainError.of(ErrorCode.GOOGLE_NOT_CONFIGURED) from None
        return self._credentials

    def _ensure_session(self) -> _HttpSession:
        if self._session is None:
            self._session = self._make_session(self._ensure_credentials())
        return self._session

    # ---------- 讀取（在背景執行緒執行） ----------

    def _fetch(self, session: _HttpSession, sheet_url: SheetUrl, email: str) -> WorksheetSnapshot:
        spreadsheet_id = sheet_url.spreadsheet_id
        deadline = self._monotonic() + TOTAL_TIMEOUT_SECONDS
        meta = self._get_json(
            session, f"{SHEETS_API}/{spreadsheet_id}", {"fields": META_FIELDS}, email, deadline
        )
        sheet = self._choose_sheet(meta.get("sheets", []), sheet_url.worksheet_id)
        properties = sheet.get("properties", {})
        grid_properties = properties.get("gridProperties", {})
        row_count = int(grid_properties.get("rowCount", 0))
        column_count = int(grid_properties.get("columnCount", 0))
        title = str(properties.get("title", ""))
        rows = self._read_values(
            session, spreadsheet_id, title, row_count, column_count, email, deadline
        )
        merges = [
            self._to_cell_range(merge, row_count, column_count) for merge in sheet.get("merges", [])
        ]
        source = SheetSource(
            url=sheet_url.url,
            spreadsheet_id=spreadsheet_id,
            spreadsheet_title=str(meta.get("properties", {}).get("title", "")),
            worksheet_id=int(properties.get("sheetId", 0)),
            worksheet_title=title,
        )
        grid = SheetGrid(rows=rows, merges=merges, sheet_column_count=column_count)
        writable = self._can_modify(session, spreadsheet_id, deadline)
        return WorksheetSnapshot(source=source, grid=grid, writable=writable)

    @staticmethod
    def _choose_sheet(sheets: list[dict[str, Any]], worksheet_id: int | None) -> dict[str, Any]:
        for sheet in sheets:
            properties = sheet.get("properties", {})
            if worksheet_id is None and properties.get("index", 0) == 0:
                return sheet
            if worksheet_id is not None and properties.get("sheetId", 0) == worksheet_id:
                return sheet
        raise DomainError.of(ErrorCode.WORKSHEET_NOT_FOUND)

    def _read_values(
        self,
        session: _HttpSession,
        spreadsheet_id: str,
        title: str,
        row_count: int,
        column_count: int,
        email: str,
        deadline: float,
    ) -> list[list[str]]:
        if row_count <= 0 or column_count <= 0:
            return []
        last_cell = CellPosition(row_count, column_count).to_a1()
        cell_range = quote(f"{self._sheet_prefix(title)}A1:{last_cell}", safe="")
        payload = self._get_json(
            session,
            f"{SHEETS_API}/{spreadsheet_id}/values/{cell_range}",
            {"valueRenderOption": "FORMATTED_VALUE", "majorDimension": "ROWS"},
            email,
            deadline,
        )
        return [[str(value) for value in row] for row in payload.get("values", [])]

    @staticmethod
    def _to_cell_range(merge: dict[str, Any], row_count: int, column_count: int) -> CellRange:
        """GridRange（0 起算、半開、缺少代表無界）→ CellRange（1 起算、含頭含尾）。"""
        return CellRange(
            start_row=int(merge.get("startRowIndex", 0)) + 1,
            start_column=int(merge.get("startColumnIndex", 0)) + 1,
            end_row=int(merge.get("endRowIndex", row_count)),
            end_column=int(merge.get("endColumnIndex", column_count)),
        )

    def _can_modify(self, session: _HttpSession, spreadsheet_id: str, deadline: float) -> bool:
        """查詢失敗或沒有剩餘時間時視為沒有編輯權限，不阻擋匯入（FR-007）。"""
        params = {"fields": "capabilities(canModifyContent)", "supportsAllDrives": "true"}
        try:
            timeout = self._timeout(deadline)
        except DomainError:
            logger.info("已用完讀取時限，未確認試算表編輯權限")
            return False
        try:
            response = session.get(f"{DRIVE_API}/{spreadsheet_id}", params=params, timeout=timeout)
            if response.status_code != 200:
                logger.info("無法確認試算表編輯權限（HTTP %s）", response.status_code)
                return False
            return bool(response.json().get("capabilities", {}).get("canModifyContent", False))
        except (requests.RequestException, GoogleAuthError, ValueError) as error:
            logger.info("無法確認試算表編輯權限（%s）", type(error).__name__)
            return False

    def _write(
        self, session: _HttpSession, source: SheetSource, writes: list[CellWrite], email: str
    ) -> None:
        prefix = self._sheet_prefix(source.worksheet_title)
        body = {
            "valueInputOption": "RAW",
            "data": [
                {"range": f"{prefix}{write.cell.to_a1()}", "values": [[write.text]]}
                for write in writes
            ],
        }
        url = f"{SHEETS_API}/{source.spreadsheet_id}/values:batchUpdate"
        timeout = self._timeout(self._monotonic() + TOTAL_TIMEOUT_SECONDS, writing=True)
        self._send(lambda: session.post(url, json=body, timeout=timeout), email, writing=True)

    @staticmethod
    def _sheet_prefix(title: str) -> str:
        """A1 範圍的工作表前綴；名稱中的 `'` 改為 `''`。"""
        return "'" + title.replace("'", "''") + "'!"

    def _send(
        self, call: Callable[[], _HttpResponse], email: str, *, writing: bool = False
    ) -> _HttpResponse:
        """送出請求並把連線錯誤與非 200 狀態轉為 DomainError（research R-17）。"""
        try:
            response = call()
        except RefreshError:
            logger.warning("Google 拒絕服務帳戶憑證（無法取得存取權杖）")
            raise DomainError.of(ErrorCode.GOOGLE_NOT_CONFIGURED) from None
        except (requests.RequestException, TransportError) as error:
            logger.warning("無法連線到 Google 試算表（%s）", type(error).__name__)
            code = ErrorCode.SHEET_WRITE_UNAVAILABLE if writing else ErrorCode.SHEET_UNAVAILABLE
            raise DomainError.of(code) from None
        if response.status_code != 200:
            raise self._status_error(response.status_code, email, writing)
        return response

    def _timeout(self, deadline: float, *, writing: bool = False) -> tuple[float, float]:
        """計算 (連線, 讀取) 逾時；總時限耗盡時依讀取／寫入回傳專用錯誤。"""
        remaining = deadline - self._monotonic()
        if remaining <= 0:
            action = "寫入" if writing else "讀取"
            logger.warning("%s Google 試算表超過 %s 秒總時限", action, TOTAL_TIMEOUT_SECONDS)
            code = ErrorCode.SHEET_WRITE_UNAVAILABLE if writing else ErrorCode.SHEET_UNAVAILABLE
            raise DomainError.of(code)
        return (min(CONNECT_TIMEOUT_SECONDS, remaining), remaining)

    def _get_json(
        self,
        session: _HttpSession,
        url: str,
        params: dict[str, str],
        email: str,
        deadline: float,
    ) -> dict[str, Any]:
        timeout = self._timeout(deadline)
        response = self._send(lambda: session.get(url, params=params, timeout=timeout), email)
        try:
            payload = response.json()
        except ValueError:
            logger.warning("Google 試算表回應格式錯誤（HTTP 200）")
            raise DomainError.of(ErrorCode.SHEET_UNAVAILABLE) from None
        if not isinstance(payload, dict):
            raise DomainError.of(ErrorCode.SHEET_UNAVAILABLE)
        return payload

    @staticmethod
    def _status_error(status: int, email: str, writing: bool = False) -> DomainError:
        logger.warning("%s Google 試算表失敗（HTTP %s）", "寫入" if writing else "讀取", status)
        if status == 404:
            return DomainError.of(ErrorCode.SHEET_NOT_FOUND)
        if status == 400:
            hint = (
                "如果這是上傳到雲端硬碟的 Excel 檔，"
                "請先在 Google 試算表中選「檔案 > 儲存為 Google 試算表」，"
                "再複製新試算表的網址。"
            )
            return DomainError.of(ErrorCode.SHEET_NOT_FOUND, [ValidationError("sheet_url", hint)])
        if status == 403:
            permission = (
                "並設為「編輯者」。"
                if writing
                else "權限至少為「檢視者」（之後匯出答案需要「編輯者」）。"
            )
            hint = f"請把試算表分享給「{email}」，{permission}"
            code = ErrorCode.SHEET_WRITE_DENIED if writing else ErrorCode.SHEET_ACCESS_DENIED
            return DomainError.of(
                code, [ValidationError("sheet_url", hint)]
            )
        if status == 401:
            return DomainError.of(ErrorCode.GOOGLE_NOT_CONFIGURED)
        code = ErrorCode.SHEET_WRITE_UNAVAILABLE if writing else ErrorCode.SHEET_UNAVAILABLE
        return DomainError.of(code)
