# HTTP API 契約：子功能 004 匯出搶答結果

沿用 [001](../../001-user-roles-groups/contracts/http-api.md)、
[002](../../002-guided-notes-import/contracts/http-api.md) 與
[003](../../003-buzz-realtime-sync/contracts/http-api.md)：Base URL、`Authorization: Bearer <token>`、JSON snake_case、
統一錯誤格式 `{ "error": { "code", "message", "details" } }`。

兩個端點都位於老師命名空間。沒有 token／token 無效回 401 `UNAUTHENTICATED`；學生 token 回 403 `FORBIDDEN`，
且不回傳目標試算表、題目、組別或答案資料（FR-009、AC-006）。

## POST `/api/teacher/buzz/results/export`

把最近一場已結束搶答的成功答案寫回原試算表。Request 無 body；前端確認對話框不屬於 request，取消時不得呼叫本端點。

### 檢查順序

| 順序 | 檢查 | HTTP | 錯誤碼 | AC |
|------|------|------|--------|----|
| 1 | 有效老師身分 | 401／403 | `UNAUTHENTICATED`／`FORBIDDEN` | AC-006 |
| 2 | 最新活動存在 | 409 | `NO_CURRENT_ACTIVITY` | — |
| 3 | 活動已結束且曾開始搶答 | 409 | `RESULTS_NOT_AVAILABLE` | AC-005 |
| 4 | 同活動的題目集與 BuzzBoard 存在 | 409 | `EXPORT_DATA_MISMATCH` | AC-010 |
| 5 | 題號、題型、label、答案與 cell 完整唯一對應 | 409 | `EXPORT_DATA_MISMATCH` | AC-010 |
| 6 | Google 當下允許寫入 | 422 | `SHEET_WRITE_DENIED` | AC-004、AC-011 |
| 7 | Google 可用 | 502 | `SHEET_WRITE_UNAVAILABLE` | edge case |

前 1～5 項失敗時不得呼叫 gateway。`QuestionSet.writable == false` 不能讓步驟 6 提前失敗；系統必須實際寫入，讓
匯入後新授予的編輯權限直接生效（AC-011）。

### 成功 200

```json
{
  "summary": {
    "activity_id": "3a678890-20d5-45e0-a148-74788fa7d6c5",
    "spreadsheet_title": "作業系統 Guided Notes",
    "worksheet_title": "學習單",
    "written_question_count": 2,
    "written_cell_count": 3
  }
}
```

- 未搶答題目不送出任何 range；全部未搶答時仍回 200，兩個 count 都為 0，Google 不收到請求（AC-003）。
- 重複呼叫回相同摘要，覆寫相同位置，不新增列或工作表（AC-009）。
- 成功 response 不含 spreadsheet id、URL、A1 位置、服務帳戶或答案。

## GET `/api/teacher/buzz/results.csv`

下載最近一場已結束搶答的結果。檢查順序與 POST 的 1～5 相同；不檢查 Google 權限，也不呼叫 Google。

### 成功 200 headers

```http
Content-Type: text/csv; charset=utf-8
Content-Disposition: attachment; filename="buzz-results-989197.csv"
Cache-Control: no-store
```

Body 以 UTF-8 BOM 開頭，內容示例：

```csv
題號,搶答成功組別,答案
1,第一組,CPU
2,第一組,（1）CPU；（2）作業系統
3,,
```

實際 body 由標準 `csv.writer` 產生；答案含逗號、雙引號或換行時會依 CSV 規則加引號與跳脫，不能以示例字串手動拼接。
組別或答案欄位以 `=`、`+`、`-`、`@`、Tab、CR 或 `'` 開頭時，欄位前加上一個 `'`（例如答案 `=1+1` 輸出為 `'=1+1`），
避免公式注入（FR-012；research R-33）。

## 004 新增錯誤碼

| code | HTTP | message | details |
|------|------|---------|---------|
| `EXPORT_DATA_MISMATCH` | 409 | 匯入題目與搶答結果無法完整對應，未寫入試算表；請建立新活動、重新匯入題目後再搶答。 | 例如「第 2 題缺少子填空（2）的答案」；不得含堆疊或物件 repr |
| `SHEET_WRITE_DENIED` | 422 | 系統沒有權限寫入這份試算表。 | `請把試算表分享給「service-account@example.iam.gserviceaccount.com」，並設為「編輯者」。` |
| `SHEET_WRITE_UNAVAILABLE` | 502 | 暫時無法寫入試算表，請稍後再試。 | 空；不得含 Google response body |

另沿用 `NO_CURRENT_ACTIVITY`、`RESULTS_NOT_AVAILABLE`、`GOOGLE_NOT_CONFIGURED`、`SHEET_NOT_FOUND`、
`UNAUTHENTICATED`、`FORBIDDEN`。CSV 若資料不一致同樣回 `EXPORT_DATA_MISMATCH`，不得產生看似成功但內容不完整的檔案。

### 沿用 `RESULTS_NOT_AVAILABLE` 時的 details

POST 與 CSV 的檢查順序 3 失敗時，message 沿用 003 的「搶答結束後才能查看結果。」，不新增錯誤碼；`details`
固定一筆、`field` 為 `status`，依最近一場活動的階段說明原因與修正方式（憲章原則 I；FR-001、FR-010）：

| 最近一場活動 | details message | AC／FR |
|--------------|-----------------|--------|
| 準備中（含已建立新活動取代原本那場） | 最近一場活動仍在準備中，尚未開始搶答，沒有可匯出的結果；請開始並結束搶答後再匯出。建立新活動後，先前活動的結果不能再匯出。 | FR-001 |
| 進行中 | 搶答仍在進行中；請先按「結束搶答」，再寫回或下載結果。 | AC-005、FR-010 |
| 已結束但從未開始搶答 | 這場活動沒有開始搶答就結束了，沒有可匯出的結果；請建立新活動、匯入題目並完成搶答後再匯出。 | FR-001 |
