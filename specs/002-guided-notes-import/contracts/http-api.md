# HTTP API 契約：子功能 002 匯入 Guided Notes

沿用子功能 001 的 [HTTP API 契約](../../001-user-roles-groups/contracts/http-api.md)：Base URL、JSON
snake_case、`Authorization: Bearer <token>`、統一錯誤格式 `{ "error": { code, message, details } }`。

## QuestionController — `/api/teacher/questions`（全部需要老師身分，FR-001）

- 沒有 token 或 token 無效：`401 UNAUTHENTICATED`。
- 學生 token：`403 FORBIDDEN`（「權限不足。」），回應不含任何題目資訊（AC-007、AC-014、FR-003）。
- 角色檢查在任何其他檢查之前（`teacher_session` 相依，同 001）。

### POST `/api/teacher/questions/import`（FR-002、FR-004 ~ FR-014）

Request：

```json
{ "sheet_url": "https://docs.google.com/spreadsheets/d/1AbC…xyz/edit#gid=123456" }
```

伺服器依下表順序檢查，遇到第一個錯誤就回傳；任何錯誤都**不改變**目前的題目清單（FR-014）：

| 順序 | 檢查 | 狀態 | 錯誤碼 | AC |
|------|------|------|--------|----|
| 1 | 老師身分 | 401／403 | `UNAUTHENTICATED`／`FORBIDDEN` | AC-007 |
| 2 | `sheet_url` 為字串（缺少、非字串） | 422 | `INVALID_REQUEST` | — |
| 3 | 有未結束的活動 | 409 | `NO_CURRENT_ACTIVITY` | AC-015 |
| 4 | 目前活動為 PREPARING | 409 | `ACTIVITY_NOT_PREPARING` | AC-006 |
| 5 | Google 試算表網址格式 | 422 | `INVALID_SHEET_URL` | AC-004 |
| 6 | 已設定服務帳戶憑證 | 503 | `GOOGLE_NOT_CONFIGURED` | AC-017 |
| 7 | 試算表存在、可讀取 | 422／422／502 | `SHEET_NOT_FOUND`／`SHEET_ACCESS_DENIED`／`SHEET_UNAVAILABLE` | AC-004 |
| 8 | 網址所指的工作表存在 | 422 | `WORKSHEET_NOT_FOUND` | AC-031 |
| 9 | 找到標題列 | 422 | `HEADER_NOT_FOUND` | AC-005、AC-011 |
| 10 | 至少一個題目起點列 | 422 | `NO_QUESTIONS` | AC-010 |
| 11 | 題號不重複 | 422 | `DUPLICATE_QUESTION_NUMBER` | AC-027 |
| 12 | 子填空標籤從 1 連續 | 422 | `INVALID_BLANK_LABELS` | AC-020 |
| 13 | 讀取後活動仍是同一個且為 PREPARING | 409 | `ACTIVITY_CHANGED` | AC-023 |

成功（200）：`{ "question_set": QuestionSetView }`，整份取代先前的題目（AC-008）。

### GET `/api/teacher/questions`（FR-018、FR-019）

| 狀態 | 情況 | Body |
|------|------|------|
| 200 | 目前活動已匯入（AC-019） | `{ "question_set": QuestionSetView }` |
| 200 | 沒有目前活動、或目前活動尚未匯入（AC-018） | `{ "question_set": null }` |

活動為 IN_PROGRESS 時仍可查看。

### QuestionSetView

```json
{
  "question_set": {
    "activity_id": "…",
    "source": {
      "url": "https://docs.google.com/spreadsheets/d/1AbC…xyz/edit#gid=123456",
      "spreadsheet_title": "第三章 Guided Notes",
      "worksheet_title": "學習單"
    },
    "imported_at": "2026-11-24T08:30:00Z",
    "writable": false,
    "service_account_email": "quiz-app@example-project.iam.gserviceaccount.com",
    "total": 4,
    "missing_numbers": [3],
    "questions": [
      { "number": 1, "kind": "GROUP", "blank_count": 2, "uses_fallback": false },
      { "number": 2, "kind": "GROUP", "blank_count": 2, "uses_fallback": true },
      { "number": 4, "kind": "SINGLE", "blank_count": 1, "uses_fallback": false },
      { "number": 5, "kind": "SINGLE", "blank_count": 1, "uses_fallback": false }
    ]
  }
}
```

| 欄位 | 說明 |
|------|------|
| `source.worksheet_title` | 來源工作表名稱（FR-018、AC-029） |
| `writable` | `false` 時前端顯示「之後匯出答案需要編輯權限」，並說明把試算表分享給 `service_account_email` 且設為「編輯者」（FR-007、AC-016） |
| `service_account_email` | 只在 `writable` 為 `false` 時提供，否則為 `null` |
| `total` | `questions` 的長度（FR-013） |
| `missing_numbers` | 1 到最大題號之間缺少的題號；空陣列表示連續（FR-012、AC-028） |
| `questions[].kind` | `SINGLE`／`GROUP`；畫面顯示為「單題」／「題組」 |
| `questions[].uses_fallback` | 有子填空使用替代位置（FR-011、AC-024），畫面標示「答案會接在標籤後面寫入」 |

**不包含**填空位置與題目敘述（FR-015、FR-018）。填空位置只保存在伺服器，供後續匯出子功能使用。

## 錯誤碼（002 新增）

沿用 001 的規則：`message` 與 HTTP 狀態由 `code` 決定、固定不變；因情況而異的內容放在 `details`。

| code | HTTP | message | `details` |
|------|------|---------|-----------|
| `INVALID_SHEET_URL` | 422 | 請輸入 Google 試算表網址。 | `sheet_url`：網址應類似 `https://docs.google.com/spreadsheets/d/…/edit#gid=…` |
| `GOOGLE_NOT_CONFIGURED` | 503 | 系統尚未設定 Google 存取憑證，請聯絡管理者。 | 空（不顯示路徑或憑證內容） |
| `SHEET_NOT_FOUND` | 422 | 找不到這份試算表，請確認網址。 | 上傳的 Excel 檔：說明要先儲存為 Google 試算表 |
| `WORKSHEET_NOT_FOUND` | 422 | 找不到網址所指的工作表，請在學習單分頁重新複製網址。 | 空 |
| `SHEET_ACCESS_DENIED` | 422 | 系統沒有權限讀取這份試算表。 | `sheet_url`：請把試算表分享給「{email}」，權限至少為「檢視者」（之後匯出需要「編輯者」） |
| `SHEET_UNAVAILABLE` | 502 | 暫時無法讀取試算表，請稍後再試。 | 空 |
| `HEADER_NOT_FOUND` | 422 | 學習單格式不符：找不到同一列含有「題號」「題目」「作答」的標題列。 | 每個缺少的標題一筆，例如「找不到「作答」。」 |
| `NO_QUESTIONS` | 422 | 找不到任何題目：標題列下方的「題號」欄沒有正整數。 | 空 |
| `DUPLICATE_QUESTION_NUMBER` | 422 | 學習單中有重複的題號，請修正後再匯入；若為同一題組，只保留第一列的題號或把題號儲存格合併。 | 每個重複題號一筆，例如「題號 3：第 8、15 列」 |
| `INVALID_BLANK_LABELS` | 422 | 題組的子填空標籤必須從（1）開始連續編號。 | 每題一筆，例如「題號 2：缺少（2）」 |
| `NO_CURRENT_ACTIVITY` | 409 | 請先建立活動。 | 空 |
| `ACTIVITY_NOT_PREPARING` | 409 | 活動已開始，無法匯入題目。如需使用其他題目，請建立新活動後再匯入。 | 空 |
| `ACTIVITY_CHANGED` | 409 | 匯入期間活動已改變或已不在「準備中」，這次匯入的題目沒有保存。請確認目前的活動後重新匯入。 | 空 |

## WebSocket

本子功能**不新增**任何 WebSocket 事件；學生連線收不到任何題目資訊（FR-003）。
