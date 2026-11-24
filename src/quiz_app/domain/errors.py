"""錯誤類別（憲章原則 I；contracts/http-api.md 錯誤碼）。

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
    """錯誤碼（contracts 錯誤碼表 15 個，加上 WebSocket 的 UNKNOWN_MESSAGE）。"""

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
