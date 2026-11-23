"""錯誤格式契約測試（SC-006；憲章原則 I；contracts/http-api.md 錯誤格式）。

本 Phase 尚未有業務端點，因此在測試中掛上暫時的路由，只驗證全域錯誤處理器。
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field


class _Body(BaseModel):
    passcode: str = Field(min_length=1)


def _install_probe_routes(app: FastAPI) -> None:
    from quiz_app.domain.errors import DomainError, ErrorCode, ValidationError

    @app.post("/_probe/validate")
    def probe_validate(body: _Body) -> dict[str, str]:
        return {"ok": body.passcode}

    @app.get("/_probe/domain-error")
    def probe_domain_error() -> None:
        raise DomainError.of(
            ErrorCode.INVALID_NICKNAME, [ValidationError(field="nickname", message="請輸入暱稱。")]
        )

    @app.get("/_probe/crash")
    def probe_crash() -> None:
        raise RuntimeError("secret internal detail")


def _assert_error_shape(body: dict[str, Any]) -> dict[str, Any]:
    assert set(body) == {"error"}
    error = body["error"]
    assert set(error) == {"code", "message", "details"}
    assert isinstance(error["details"], list)
    return error


def test_missing_required_field_returns_invalid_request_in_chinese(app: FastAPI) -> None:
    _install_probe_routes(app)
    with TestClient(app) as client:
        response = client.post("/_probe/validate", json={})
    assert response.status_code == 422
    error = _assert_error_shape(response.json())
    assert error["code"] == "INVALID_REQUEST"
    assert error["message"] == "送出的資料格式不正確，請檢查標示的欄位。"
    assert error["details"] == [{"field": "passcode", "message": "此欄位為必填。"}]


def test_empty_string_field_is_reported(app: FastAPI) -> None:
    _install_probe_routes(app)
    with TestClient(app) as client:
        response = client.post("/_probe/validate", json={"passcode": ""})
    error = _assert_error_shape(response.json())
    assert error["details"] == [{"field": "passcode", "message": "此欄位不可為空白。"}]


def test_domain_error_uses_fixed_message_and_details(app: FastAPI) -> None:
    _install_probe_routes(app)
    with TestClient(app) as client:
        response = client.get("/_probe/domain-error")
    assert response.status_code == 422
    error = _assert_error_shape(response.json())
    assert error == {
        "code": "INVALID_NICKNAME",
        "message": "暱稱不符合規定。",
        "details": [{"field": "nickname", "message": "請輸入暱稱。"}],
    }


def test_unexpected_exception_returns_500_without_internals(app: FastAPI) -> None:
    _install_probe_routes(app)
    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/_probe/crash")
    assert response.status_code == 500
    error = _assert_error_shape(response.json())
    assert error["code"] == "INTERNAL_ERROR"
    assert error["message"] == "系統發生錯誤，請稍後再試。"
    assert "secret internal detail" not in response.text
    assert "Traceback" not in response.text
