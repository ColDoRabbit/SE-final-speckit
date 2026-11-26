"""錯誤類別（憲章原則 I；001 與 002 contracts/http-api.md 錯誤碼）。

錯誤一律以 `DomainError.of(code, details)` 建立：`message` 與 HTTP 狀態由 `code` 決定、固定不變，
因情況而異的說明放在 `details`。
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


@dataclass(frozen=True)
class ValidationError:
    """單一欄位的驗證錯誤，`message` 為繁體中文。"""

    field: str
    message: str


class ErrorCode(StrEnum):
    """錯誤碼：001 的 15 個、WebSocket 1 個、002 的 13 個、003 的 12 個、004 的 3 個。"""

    UNAUTHENTICATED = "UNAUTHENTICATED"
    FORBIDDEN = "FORBIDDEN"
    WRONG_PASSCODE = "WRONG_PASSCODE"
    PASSCODE_NOT_CONFIGURED = "PASSCODE_NOT_CONFIGURED"
    INVALID_REQUEST = "INVALID_REQUEST"
    INVALID_GROUPS = "INVALID_GROUPS"
    CONFIRM_END_REQUIRED = "CONFIRM_END_REQUIRED"
    INVALID_JOIN_CODE = "INVALID_JOIN_CODE"
    ACTIVITY_NOT_FOUND = "ACTIVITY_NOT_FOUND"
    ACTIVITY_ENDED = "ACTIVITY_ENDED"
    GROUP_REQUIRED = "GROUP_REQUIRED"
    GROUP_NOT_FOUND = "GROUP_NOT_FOUND"
    INVALID_NICKNAME = "INVALID_NICKNAME"
    GROUP_LOCKED = "GROUP_LOCKED"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    UNKNOWN_MESSAGE = "UNKNOWN_MESSAGE"
    # 子功能 002：匯入 Guided Notes
    INVALID_SHEET_URL = "INVALID_SHEET_URL"
    GOOGLE_NOT_CONFIGURED = "GOOGLE_NOT_CONFIGURED"
    SHEET_NOT_FOUND = "SHEET_NOT_FOUND"
    WORKSHEET_NOT_FOUND = "WORKSHEET_NOT_FOUND"
    SHEET_ACCESS_DENIED = "SHEET_ACCESS_DENIED"
    SHEET_UNAVAILABLE = "SHEET_UNAVAILABLE"
    HEADER_NOT_FOUND = "HEADER_NOT_FOUND"
    NO_QUESTIONS = "NO_QUESTIONS"
    DUPLICATE_QUESTION_NUMBER = "DUPLICATE_QUESTION_NUMBER"
    INVALID_BLANK_LABELS = "INVALID_BLANK_LABELS"
    NO_CURRENT_ACTIVITY = "NO_CURRENT_ACTIVITY"
    ACTIVITY_NOT_PREPARING = "ACTIVITY_NOT_PREPARING"
    ACTIVITY_CHANGED = "ACTIVITY_CHANGED"
    # 子功能 003：搶答流程與即時同步
    QUESTIONS_NOT_IMPORTED = "QUESTIONS_NOT_IMPORTED"
    BUZZ_ALREADY_STARTED = "BUZZ_ALREADY_STARTED"
    ACTIVITY_NOT_IN_PROGRESS = "ACTIVITY_NOT_IN_PROGRESS"
    NOT_IN_GROUP = "NOT_IN_GROUP"
    BUZZ_NOT_STARTED = "BUZZ_NOT_STARTED"
    BUZZ_ENDED = "BUZZ_ENDED"
    QUESTION_NOT_FOUND = "QUESTION_NOT_FOUND"
    INCOMPLETE_ANSWER = "INCOMPLETE_ANSWER"
    INVALID_ANSWER = "INVALID_ANSWER"
    ALREADY_SUBMITTED = "ALREADY_SUBMITTED"
    QUESTION_ALREADY_TAKEN = "QUESTION_ALREADY_TAKEN"
    RESULTS_NOT_AVAILABLE = "RESULTS_NOT_AVAILABLE"
    # 子功能 004：匯出搶答結果
    EXPORT_DATA_MISMATCH = "EXPORT_DATA_MISMATCH"
    SHEET_WRITE_DENIED = "SHEET_WRITE_DENIED"
    SHEET_WRITE_UNAVAILABLE = "SHEET_WRITE_UNAVAILABLE"


_ERROR_SPECS: dict[ErrorCode, tuple[int, str]] = {
    ErrorCode.UNAUTHENTICATED: (401, "身分已失效，請重新選擇角色。"),
    ErrorCode.FORBIDDEN: (403, "權限不足。"),
    ErrorCode.WRONG_PASSCODE: (401, "老師通行碼錯誤。"),
    ErrorCode.PASSCODE_NOT_CONFIGURED: (503, "系統尚未設定老師通行碼，請聯絡管理者。"),
    ErrorCode.INVALID_REQUEST: (422, "送出的資料格式不正確，請檢查標示的欄位。"),
    ErrorCode.INVALID_GROUPS: (422, "組別設定有誤，請修正後再送出。"),
    ErrorCode.CONFIRM_END_REQUIRED: (409, "目前還有未結束的活動，請確認要結束它後再建立新活動。"),
    ErrorCode.INVALID_JOIN_CODE: (422, "活動代碼必須是 6 位數字。"),
    ErrorCode.ACTIVITY_NOT_FOUND: (404, "找不到這個活動，請確認活動代碼。"),
    ErrorCode.ACTIVITY_ENDED: (410, "活動已結束，無法加入。"),
    ErrorCode.GROUP_REQUIRED: (422, "請選擇組別。"),
    ErrorCode.GROUP_NOT_FOUND: (404, "這個活動沒有您輸入的組別。"),
    ErrorCode.INVALID_NICKNAME: (422, "暱稱不符合規定。"),
    ErrorCode.GROUP_LOCKED: (409, "活動已開始，無法更換組別。"),
    ErrorCode.INTERNAL_ERROR: (500, "系統發生錯誤，請稍後再試。"),
    ErrorCode.UNKNOWN_MESSAGE: (400, "無法辨識的訊息類型。"),
    # 子功能 002（specs/002-guided-notes-import/contracts/http-api.md 錯誤碼表，逐字相同）
    ErrorCode.INVALID_SHEET_URL: (422, "請輸入 Google 試算表網址。"),
    ErrorCode.GOOGLE_NOT_CONFIGURED: (503, "系統尚未設定 Google 存取憑證，請聯絡管理者。"),
    ErrorCode.SHEET_NOT_FOUND: (422, "找不到這份試算表，請確認網址。"),
    ErrorCode.WORKSHEET_NOT_FOUND: (
        422,
        "找不到網址所指的工作表，請在學習單分頁重新複製網址。",
    ),
    ErrorCode.SHEET_ACCESS_DENIED: (422, "系統沒有權限讀取這份試算表。"),
    ErrorCode.SHEET_UNAVAILABLE: (502, "暫時無法讀取試算表，請稍後再試。"),
    ErrorCode.HEADER_NOT_FOUND: (
        422,
        "學習單格式不符：找不到同一列含有「題號」「題目」「作答」的標題列。",
    ),
    ErrorCode.NO_QUESTIONS: (422, "找不到任何題目：標題列下方的「題號」欄沒有正整數。"),
    ErrorCode.DUPLICATE_QUESTION_NUMBER: (
        422,
        "學習單中有重複的題號，請修正後再匯入；若為同一題組，只保留第一列的題號或把題號儲存格合併。",
    ),
    ErrorCode.INVALID_BLANK_LABELS: (422, "題組的子填空標籤必須從（1）開始連續編號。"),
    ErrorCode.NO_CURRENT_ACTIVITY: (409, "請先建立活動。"),
    ErrorCode.ACTIVITY_NOT_PREPARING: (
        409,
        "活動已開始，無法匯入題目。如需使用其他題目，請建立新活動後再匯入。",
    ),
    ErrorCode.ACTIVITY_CHANGED: (
        409,
        "匯入期間活動已改變或已不在「準備中」，這次匯入的題目沒有保存。請確認目前的活動後重新匯入。",
    ),
    # 子功能 003（specs/003-buzz-realtime-sync/contracts/http-api.md 錯誤碼表，逐字相同）
    ErrorCode.QUESTIONS_NOT_IMPORTED: (409, "請先匯入題目，再開始搶答。"),
    ErrorCode.BUZZ_ALREADY_STARTED: (
        409,
        "這場活動的搶答已經開始或已結束，無法再次開始；如需重新搶答，請建立新活動。",
    ),
    ErrorCode.ACTIVITY_NOT_IN_PROGRESS: (
        409,
        "活動不在進行中，無法結束搶答；請重新整理頁面確認目前階段。",
    ),
    ErrorCode.NOT_IN_GROUP: (409, "請先以活動代碼加入組別，再作答。"),
    ErrorCode.BUZZ_NOT_STARTED: (409, "搶答尚未開始，請等老師開始搶答。"),
    ErrorCode.BUZZ_ENDED: (409, "搶答已結束，無法再送出答案；請等待老師公布搶答結果。"),
    ErrorCode.QUESTION_NOT_FOUND: (404, "這個活動沒有這一題，請重新整理作答畫面。"),
    ErrorCode.INCOMPLETE_ANSWER: (422, "每個填空都必須填寫答案。"),
    ErrorCode.INVALID_ANSWER: (422, "答案不符合規定，請修正後再送出。"),
    ErrorCode.ALREADY_SUBMITTED: (
        409,
        "本組已搶答成功這一題，答案不能修改；請選擇其他題目作答。",
    ),
    ErrorCode.QUESTION_ALREADY_TAKEN: (409, "這一題已被搶答，請選擇其他題目。"),
    ErrorCode.RESULTS_NOT_AVAILABLE: (409, "搶答結束後才能查看結果。"),
    # 子功能 004（specs/004-export-buzz-results/contracts/http-api.md，逐字相同）
    ErrorCode.EXPORT_DATA_MISMATCH: (
        409,
        "匯入題目與搶答結果無法完整對應，未寫入試算表；請建立新活動、重新匯入題目後再搶答。",
    ),
    ErrorCode.SHEET_WRITE_DENIED: (422, "系統沒有權限寫入這份試算表。"),
    ErrorCode.SHEET_WRITE_UNAVAILABLE: (502, "暫時無法寫入試算表，請稍後再試。"),
}


class DomainError(Exception):
    """業務錯誤；只能以 `DomainError.of` 建立。"""

    def __init__(
        self, code: ErrorCode, message: str, http_status: int, details: list[ValidationError]
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.details = details

    @classmethod
    def of(cls, code: ErrorCode, details: list[ValidationError] | None = None) -> DomainError:
        """依錯誤碼查表建立錯誤，`details` 放個別欄位的說明。"""
        http_status, message = _ERROR_SPECS[code]
        return cls(code, message, http_status, list(details or []))
