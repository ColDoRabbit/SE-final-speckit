"""全域錯誤處理（憲章原則 I；contracts/http-api.md 錯誤格式）。

所有錯誤回應都是 `{"error": {"code", "message", "details"}}`，`message` 為繁體中文；
未預期例外的詳細內容只寫入伺服器 log，不回傳給使用者，也不記錄通行碼或 token（憲章原則 II）。
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from quiz_app.domain.errors import DomainError, ErrorCode, ValidationError

logger = logging.getLogger(__name__)

_PYDANTIC_MESSAGES: dict[str, str] = {
    "missing": "此欄位為必填。",
    "string_too_short": "此欄位不可為空白。",
    "string_type": "此欄位必須是文字。",
    "bool_type": "此欄位必須是 true 或 false。",
    "bool_parsing": "此欄位必須是 true 或 false。",
    "list_type": "此欄位必須是清單。",
    "json_invalid": "送出的內容不是合法的 JSON。",
    "model_attributes_type": "送出的內容必須是 JSON 物件。",
}
_DEFAULT_FIELD_MESSAGE = "此欄位格式不正確。"


def error_response(error: DomainError) -> JSONResponse:
    """把 DomainError 轉成統一錯誤格式的回應。"""
    body = {
        "error": {
            "code": error.code.value,
            "message": error.message,
            "details": [{"field": d.field, "message": d.message} for d in error.details],
        }
    }
    return JSONResponse(status_code=error.http_status, content=body)


def _field_path(location: Sequence[Any]) -> str:
    parts = [str(part) for part in location if part != "body"]
    return ".".join(parts) if parts else "body"


def to_validation_details(errors: Sequence[Any]) -> list[ValidationError]:
    """把 Pydantic 的錯誤清單轉成繁體中文的欄位說明。"""
    return [
        ValidationError(
            field=_field_path(error.get("loc", ())),
            message=_PYDANTIC_MESSAGES.get(str(error.get("type")), _DEFAULT_FIELD_MESSAGE),
        )
        for error in errors
    ]


async def _handle_domain_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, DomainError)
    return error_response(exc)


async def _handle_request_validation(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    details = to_validation_details(exc.errors())
    return error_response(DomainError.of(ErrorCode.INVALID_REQUEST, details))


async def _handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("未預期的錯誤：%s %s", request.method, request.url.path)
    return error_response(DomainError.of(ErrorCode.INTERNAL_ERROR))


def register_error_handlers(app: FastAPI) -> None:
    """在 app 上註冊三種錯誤處理器。"""
    app.add_exception_handler(DomainError, _handle_domain_error)
    app.add_exception_handler(RequestValidationError, _handle_request_validation)
    app.add_exception_handler(Exception, _handle_unexpected)
