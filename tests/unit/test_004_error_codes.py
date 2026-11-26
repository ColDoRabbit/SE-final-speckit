"""004 HTTP 錯誤契約必須與 contracts/http-api.md 逐字相同（FR-007、FR-008）。"""

from quiz_app.domain.errors import DomainError, ErrorCode


def test_004_export_error_codes_match_contract() -> None:
    expected = {
        ErrorCode.EXPORT_DATA_MISMATCH: (
            409,
            "匯入題目與搶答結果無法完整對應，未寫入試算表；請建立新活動、重新匯入題目後再搶答。",
        ),
        ErrorCode.SHEET_WRITE_DENIED: (422, "系統沒有權限寫入這份試算表。"),
        ErrorCode.SHEET_WRITE_UNAVAILABLE: (502, "暫時無法寫入試算表，請稍後再試。"),
    }

    for code, (status, message) in expected.items():
        error = DomainError.of(code)
        assert error.http_status == status
        assert error.message == message

