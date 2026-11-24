"""外部整合（子功能 002）。

- `GuidedNotesGateway`（guided_notes_gateway.py）：讀寫老師線上學習單的介面。
- `GoogleSheetsGateway`（google_sheets_gateway.py）：以服務帳戶呼叫 Sheets／Drive API 的實作。

憑證路徑由 `.env` 的 `GOOGLE_SERVICE_ACCOUNT_FILE` 提供（憲章原則 II）；解析與寫回時一律依內容標記
動態定位，不得寫死儲存格或列號（憲章原則 V）。
"""
