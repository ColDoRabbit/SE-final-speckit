# HTTP API 契約：子功能 001 使用者角色與組別

**Base URL**：`http://127.0.0.1:8000`（只監聽本機，research R-06）
**格式**：JSON（UTF-8）；欄位名稱使用 snake_case。
**身分**：除「進入角色」外，所有 `/api/*` 請求都必須帶 `Authorization: Bearer <token>`。token 存在
該分頁的 `sessionStorage`，不使用 cookie（FR-019、research R-01）。

## 錯誤格式

所有錯誤回應（4xx／5xx）都使用同一格式，`message` 為給使用者看的繁體中文說明（憲章原則 I）：

```json
{
  "error": {
    "code": "INVALID_GROUPS",
    "message": "組別設定有誤，請修正後再送出。",
    "details": [
      { "field": "group_names[1]", "message": "組別名稱「第一組」重複。" }
    ]
  }
}
```

`details` 沒有內容時為空陣列。

## 頁面（不含資料的 HTML 外殼）

| Method | Path | 說明 |
|--------|------|------|
| GET | `/` | 角色進入畫面（RoleEntryView） |
| GET | `/teacher` | 老師管理畫面（TeacherConsoleView）；資料一律由下方受保護 API 取得（research R-02） |
| GET | `/student` | 學生加入畫面與等待畫面（StudentJoinView、GroupWaitingView） |
| GET | `/static/*` | JavaScript、CSS |

---

## AuthController — `/api/sessions`

### POST `/api/sessions/teacher`（FR-001、FR-002）

Request：`{ "passcode": "string" }`

| 狀態 | 情況 | Body |
|------|------|------|
| 201 | 通行碼正確 | `{ "token": "…", "role": "TEACHER" }` |
| 401 | 通行碼錯誤（AC-008） | `WRONG_PASSCODE` |
| 422 | `passcode` 缺少或為空字串 | `INVALID_REQUEST` |
| 503 | 伺服器未設定 `TEACHER_PASSCODE` | `PASSCODE_NOT_CONFIGURED` |

### POST `/api/sessions/student`（FR-001）

Request：無 body。

| 狀態 | Body |
|------|------|
| 201 | `{ "token": "…", "role": "STUDENT" }` |

### GET `/api/sessions/me`（FR-019：分頁重新整理後還原畫面）

| 狀態 | 情況 | Body |
|------|------|------|
| 200 | token 有效 | 見下方範例 |
| 401 | 沒有 token 或 token 無效（例如伺服器重新啟動後） | `UNAUTHENTICATED` |

```json
{
  "role": "STUDENT",
  "participant": {
    "activity": { "activity_id": "…", "join_code": "042917", "status": "PREPARING", "version": 1 },
    "group": { "group_id": "…", "name": "第一組" },
    "nickname": "小明",
    "online": true
  }
}
```

老師或尚未加入的學生，`participant` 為 `null`。

---

## ActivityController — `/api/teacher`（全部需要老師身分，FR-014）

非老師 token 一律回 `403 FORBIDDEN`（「權限不足」）且不含任何管理資料（AC-004、AC-011、AC-023）；
沒有 token 或 token 無效回 `401 UNAUTHENTICATED`。

### GET `/api/teacher/activity`（FR-003：目前的活動）

| 狀態 | Body |
|------|------|
| 200 | `{ "activity": ActivityView \| null }` |

```json
{
  "activity": {
    "activity_id": "…",
    "join_code": "042917",
    "status": "PREPARING",
    "version": 1,
    "created_at": "2026-11-24T08:00:00Z",
    "groups": [ { "group_id": "…", "name": "第一組" } ]
  }
}
```

### POST `/api/teacher/activities`（FR-003 ~ FR-005）

Request：

```json
{ "group_names": ["第一組", "第二組", "第三組"], "confirm_end_current": false }
```

`confirm_end_current` 選填，預設 `false`。

| 狀態 | 情況 | Body |
|------|------|------|
| 201 | 建立成功（AC-005、AC-027） | `{ "activity": ActivityView }` |
| 409 | 已有未結束的活動且 `confirm_end_current` 不是 `true`（AC-029） | `CONFIRM_END_REQUIRED` |
| 422 | 組別數、名稱長度或重複不符（AC-006、AC-007） | `INVALID_GROUPS`（`details` 逐項列出） |

處理順序：先檢查確認，再驗證組別。驗證失敗時**不會**結束舊活動。

### GET `/api/teacher/activities/{activity_id}/roster`（FR-010、FR-011）

| 狀態 | 情況 | Body |
|------|------|------|
| 200 | | `RosterView` |
| 404 | 活動不存在 | `ACTIVITY_NOT_FOUND` |

```json
{
  "activity_id": "…",
  "groups": [
    { "group_id": "…", "name": "第一組", "online_count": 2, "member_nicknames": ["小明", "小明"] },
    { "group_id": "…", "name": "第二組", "online_count": 0, "member_nicknames": [] }
  ]
}
```

`groups` 依建立時的順序列出，包含 0 人的組（AC-013）。

---

## JoinController — `/api/join`、`/api/leave`（需要學生身分）

老師 token 呼叫這些 API 回 `403 FORBIDDEN`。

### GET `/api/activities/{join_code}/groups`（FR-006、FR-007：取得可選組別）

| 狀態 | 情況 | Body |
|------|------|------|
| 200 | | `{ "status": "PREPARING", "groups": [ { "group_id": "…", "name": "第一組" } ] }` |
| 422 | 代碼不是 6 碼數字 | `INVALID_JOIN_CODE` |
| 404 | 找不到活動（AC-010） | `ACTIVITY_NOT_FOUND` |
| 410 | 活動已結束（AC-016） | `ACTIVITY_ENDED` |

### POST `/api/join`（FR-006 ~ FR-009、FR-015 ~ FR-017）

Request：

```json
{ "join_code": "042917", "group_name": "第一組", "nickname": "小明" }
```

`group_name` 可以是從清單選擇的名稱，也可以是學生自己輸入的名稱（比對規則同 FR-005）。

伺服器依下表順序檢查，遇到第一個錯誤就回傳：

| 順序 | 檢查 | 狀態 | 錯誤碼 | AC |
|------|------|------|--------|----|
| 1 | 代碼格式 | 422 | `INVALID_JOIN_CODE` | AC-010 |
| 2 | 活動存在 | 404 | `ACTIVITY_NOT_FOUND` | AC-010 |
| 3 | 活動未結束 | 410 | `ACTIVITY_ENDED` | AC-016 |
| 4 | 已選組別（非空白） | 422 | `GROUP_REQUIRED` | AC-002 |
| 5 | 組別屬於此活動 | 404 | `GROUP_NOT_FOUND` | AC-009 |
| 6 | 暱稱 1～20 字（不檢查重複） | 422 | `INVALID_NICKNAME` | AC-017、AC-028 |
| 7 | 進行中不可換組 | 409 | `GROUP_LOCKED` | AC-020 |

成功（200）：

```json
{
  "activity": { "activity_id": "…", "join_code": "042917", "status": "PREPARING", "version": 1 },
  "group": { "group_id": "…", "name": "第一組" },
  "nickname": "小明"
}
```

副作用：推播 `roster.updated` 給老師（見 [websocket.md](./websocket.md)）。

### POST `/api/leave`（FR-021）

| 狀態 | 情況 |
|------|------|
| 204 | 已離開；若原本就未加入或已離開，同樣回 204（冪等） |

副作用：原本在線時，推播 `roster.updated` 給老師（AC-014）。

---

## 錯誤碼

錯誤一律以 `DomainError.of(code, details)` 建立：`message` 與 HTTP 狀態由 `code` 決定、**固定不變**；
因情況而異的說明（欄位、名稱）一律放在 `details`。前端以 `showError` 同時顯示 `message` 與
`details`，例如 AC-017 會顯示「暱稱不符合規定。」與「請輸入暱稱。」。

| code | HTTP | message |
|------|------|-----------------|
| `UNAUTHENTICATED` | 401 | 身分已失效，請重新選擇角色。 |
| `FORBIDDEN` | 403 | 權限不足。 |
| `WRONG_PASSCODE` | 401 | 老師通行碼錯誤。 |
| `PASSCODE_NOT_CONFIGURED` | 503 | 系統尚未設定老師通行碼，請聯絡管理者。 |
| `INVALID_REQUEST` | 422 | 送出的資料格式不正確，請檢查標示的欄位。（各欄位說明在 `details`） |
| `INVALID_GROUPS` | 422 | 組別設定有誤，請修正後再送出。 |
| `CONFIRM_END_REQUIRED` | 409 | 目前還有未結束的活動，請確認要結束它後再建立新活動。 |
| `INVALID_JOIN_CODE` | 422 | 活動代碼必須是 6 位數字。 |
| `ACTIVITY_NOT_FOUND` | 404 | 找不到這個活動，請確認活動代碼。 |
| `ACTIVITY_ENDED` | 410 | 活動已結束，無法加入。 |
| `GROUP_REQUIRED` | 422 | 請選擇組別。 |
| `GROUP_NOT_FOUND` | 404 | 這個活動沒有您輸入的組別。（`details`：`group_name` — 沒有名為「X」的組別。） |
| `INVALID_NICKNAME` | 422 | 暱稱不符合規定。（`details`：`nickname` — 「請輸入暱稱。」或「暱稱不可超過 20 個字。」） |
| `GROUP_LOCKED` | 409 | 活動已開始，無法更換組別。 |
| `INTERNAL_ERROR` | 500 | 系統發生錯誤，請稍後再試。（詳細內容只寫入伺服器 log，不含機敏資料） |
