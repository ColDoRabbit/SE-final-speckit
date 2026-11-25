# HTTP API 契約：子功能 003 搶答流程與即時同步

沿用 [001](../../001-user-roles-groups/contracts/http-api.md) 與
[002](../../002-guided-notes-import/contracts/http-api.md)：Base URL、JSON snake_case、`Authorization: Bearer <token>`、
統一錯誤格式 `{ "error": { code, message, details } }`。所有端點為 `async def`，呼叫同步的服務方法（research R-23）。

## BuzzController — 老師（`/api/teacher/buzz`，需要老師身分）

沒有 token 或無效：401 `UNAUTHENTICATED`；學生 token：403 `FORBIDDEN`，回應不含任何作答資料（AC-011、AC-019）。

### POST `/api/teacher/buzz/start`（FR-001、FR-003）

Request：無 body。依序檢查，遇到第一個錯誤就回傳；任何錯誤都不改變活動狀態：

| 順序 | 檢查 | 狀態 | 錯誤碼 | AC |
|------|------|------|--------|----|
| 1 | 老師身分 | 401／403 | `UNAUTHENTICATED`／`FORBIDDEN` | AC-011 |
| 2 | 已建立活動（最近一場，可能已結束；結束後再開始才能說明「已結束」） | 409 | `NO_CURRENT_ACTIVITY`（002） | — |
| 3 | 活動為準備中 | 409 | `BUZZ_ALREADY_STARTED`（`details` 說明目前階段） | AC-009 |
| 4 | 已匯入題目 | 409 | `QUESTIONS_NOT_IMPORTED` | AC-008 |

成功 200：`{ "activity": ActivityStateView }`（001 的 `ActivityStateView`，`status` 為 `IN_PROGRESS`，另含
`results_available: false`）。副作用：推播 `activity.state_changed`、`buzz.progress`、`buzz.board`（見
[websocket.md](./websocket.md)）。

### POST `/api/teacher/buzz/end`（FR-002 ~ FR-004）

Request：無 body（確認對話框在前端，AC-010）。

| 順序 | 檢查 | 狀態 | 錯誤碼 |
|------|------|------|--------|
| 1 | 老師身分 | 401／403 | `UNAUTHENTICATED`／`FORBIDDEN` |
| 2 | 已建立活動（最近一場，可能已結束） | 409 | `NO_CURRENT_ACTIVITY` |
| 3 | 活動為進行中 | 409 | `ACTIVITY_NOT_IN_PROGRESS` |

成功 200：`{ "activity": ActivityStateView }`（`status` 為 `ENDED`、`results_available: true`）。副作用：推播
`activity.state_changed`。

### GET `/api/teacher/buzz/board`（FR-014、FR-016）

回傳最近一場活動（進行中或已結束）的作答總覽；最近一場活動尚未開始搶答時為 `null`。

```json
{
  "board": {
    "activity": { "activity_id": "…", "join_code": "042917", "status": "IN_PROGRESS", "version": 2, "results_available": false },
    "activity_id": "…",
    "version": 3,
    "groups": [ { "group_id": "…", "name": "第一組" }, { "group_id": "…", "name": "第二組" } ],
    "questions": [
      {
        "number": 1, "kind": "GROUP", "blank_labels": [1, 2], "taken": true,
        "winner_group_name": "第一組",
        "winner": {
          "group_id": "…", "group_name": "第一組", "nickname": "小明",
          "answers": [ { "label": 1, "text": "葉綠體" }, { "label": 2, "text": "二氧化碳" } ],
          "received_at": "2026-11-25T08:31:02Z", "sequence": 1
        }
      },
      { "number": 2, "kind": "SINGLE", "blank_labels": [null], "taken": false,
        "winner_group_name": null, "winner": null }
    ]
  }
}
```

## BuzzController — 學生（`/api/buzz`，需要學生身分）

老師 token 呼叫：403 `FORBIDDEN`。沒有 token：401。

### GET `/api/buzz/sheet`（FR-003、FR-006、FR-013；AC-022、AC-023）

重新整理或加入後取得作答表。學生未加入組別（或已離開）：409 `NOT_IN_GROUP`；所屬活動仍在準備中：409
`BUZZ_NOT_STARTED`。

成功 200：`BuzzProgressView`，與推播 `buzz.progress` 的 payload 相同，另加 `status` 與 `own_group_name`：

```json
{
  "activity_id": "…",
  "version": 3,
  "status": "IN_PROGRESS",
  "own_group_name": "第二組",
  "questions": [
    { "number": 1, "blank_labels": [1, 2], "taken": true, "winner_group_name": "第一組" },
    { "number": 2, "blank_labels": [null], "taken": false, "winner_group_name": null }
  ]
}
```

**不含任何答案**（research R-25）。每題只有題號、子填空編號（畫輸入欄位所需的題目結構）、是否已被搶答與搶到的組別
名稱；「本組搶答成功」由前端比對 `winner_group_name` 與 `own_group_name` 得出（001 規定同一活動的組別名稱不重複）。

### POST `/api/buzz/answers`（FR-005 ~ FR-011）

Request（不接受任何時間欄位，research R-23）：

```json
{ "question_number": 1, "answers": ["葉綠體", "二氧化碳"] }
```

`answers` 依子填空順序；單題為一個元素的陣列。依序檢查，遇到第一個錯誤就回傳；任何錯誤都不產生作答紀錄：

| 順序 | 檢查 | 狀態 | 錯誤碼 | AC |
|------|------|------|--------|----|
| 1 | 學生身分 | 401／403 | `UNAUTHENTICATED`／`FORBIDDEN` | — |
| 2 | 請求格式（`question_number` 整數、`answers` 字串陣列） | 422 | `INVALID_REQUEST` | — |
| 3 | 已加入目前活動的組別且未離開 | 409 | `NOT_IN_GROUP` | AC-014 |
| 4 | 活動不在準備中 | 409 | `BUZZ_NOT_STARTED` | — |
| 5 | 活動未結束 | 409 | `BUZZ_ENDED` | AC-006 |
| 6 | 題號存在 | 404 | `QUESTION_NOT_FOUND` | — |
| 7 | 每個子填空都有答案且不只空白 | 422 | `INCOMPLETE_ANSWER` | AC-004、AC-015 |
| 8 | 答案數不超過子填空數、每個 ≤ 200 字 | 422 | `INVALID_ANSWER` | AC-015 |
| 9 | 本組尚未搶到這一題 | 409 | `ALREADY_SUBMITTED` | AC-012、AC-017 |
| 10 | 這一題尚未被其他組搶到 | 409 | `QUESTION_ALREADY_TAKEN`（`details` 含搶到的組別名稱） | AC-029 |

成功 200（**不回傳答案**）：

```json
{ "question_number": 1, "status": "OWN_GROUP_WON", "version": 4 }
```

副作用：推播 `buzz.progress`（該活動所有學生）、`buzz.board`（老師）。

### GET `/api/buzz/results`（FR-015；AC-005、AC-007）

| 狀態 | 情況 | Body |
|------|------|------|
| 200 | 所屬活動已結束且曾開始搶答 | `BuzzResultView` |
| 409 | 搶答尚未結束 | `RESULTS_NOT_AVAILABLE` |
| 409 | 未加入任何活動 | `NOT_IN_GROUP` |

```json
{
  "activity_id": "…",
  "questions": [
    { "number": 1, "kind": "GROUP", "winner_group_name": "第一組",
      "answers": [ { "label": 1, "text": "葉綠體" }, { "label": 2, "text": "二氧化碳" } ] },
    { "number": 2, "kind": "SINGLE", "winner_group_name": null, "answers": null }
  ]
}
```

結果只含每題搶答成功的組別與答案（每題最多一筆作答，FR-010），不含送出者的 session。004 的結果檢視與匯出
沿用同一份資料（research R-27）。

## 001 端點的調整

- `ActivityStateView`（`activity.state_changed`、`/api/sessions/me`、加入回應等）新增 `results_available: bool`。
- `GET /api/teacher/activity` 不變（只回傳未結束的活動）；結束後的結果改由 `GET /api/teacher/buzz/board` 取得。

## 錯誤碼（003 新增）

| code | HTTP | message | `details` |
|------|------|---------|-----------|
| `QUESTIONS_NOT_IMPORTED` | 409 | 請先匯入題目，再開始搶答。 | 空 |
| `BUZZ_ALREADY_STARTED` | 409 | 這場活動的搶答已經開始或已結束，無法再次開始；如需重新搶答，請建立新活動。 | 「目前階段：進行中」或「目前階段：已結束」 |
| `ACTIVITY_NOT_IN_PROGRESS` | 409 | 活動不在進行中，無法結束搶答；請重新整理頁面確認目前階段。 | 空 |
| `NOT_IN_GROUP` | 409 | 請先以活動代碼加入組別，再作答。 | 空 |
| `BUZZ_NOT_STARTED` | 409 | 搶答尚未開始，請等老師開始搶答。 | 空 |
| `BUZZ_ENDED` | 409 | 搶答已結束，無法再送出答案；請等待老師公布搶答結果。 | 空 |
| `QUESTION_NOT_FOUND` | 404 | 這個活動沒有這一題，請重新整理作答畫面。 | `question_number` |
| `INCOMPLETE_ANSWER` | 422 | 每個填空都必須填寫答案。 | 每個未填寫的子填空一筆，例如「（2）尚未填寫」 |
| `INVALID_ANSWER` | 422 | 答案不符合規定，請修正後再送出。 | 例如「（1）超過 200 字」「這一題只有 2 個填空」 |
| `ALREADY_SUBMITTED` | 409 | 本組已搶答成功這一題，答案不能修改；請選擇其他題目作答。 | 空 |
| `QUESTION_ALREADY_TAKEN` | 409 | 這一題已被搶答，請選擇其他題目。 | 「已被第二組搶答」 |
| `RESULTS_NOT_AVAILABLE` | 409 | 搶答結束後才能查看結果。 | 空 |
