# WebSocket 契約：子功能 001 使用者角色與組別

**Endpoint**：`ws://127.0.0.1:8000/ws`（RealtimeGateway）
**連線數**：每個分頁一條；heartbeat、人數更新、活動狀態通知都走這條連線（research R-03）。
**訊息格式**：JSON 信封，所有訊息都是

```json
{ "type": "string", "payload": { } }
```

## 連線流程

```text
用戶端                                    伺服器
  │ ── WebSocket 連線 ───────────────────▶ │
  │ ── {"type":"auth","payload":{token}} ▶ │  驗證 token（5 秒內未送 auth 則關閉，4401）
  │ ◀─ {"type":"auth.ok", ...} ───────────  │  註冊到 ConnectionHub
  │ ◀─ 初始快照（見下方）───────────────────  │
  │ ── {"type":"heartbeat"}（每 10 秒）──▶ │  更新 last_seen（只有學生）
  │ ◀─ 伺服器事件（隨時推播）─────────────  │
```

## 用戶端 → 伺服器

| type | payload | 說明 |
|------|---------|------|
| `auth` | `{ "token": "…" }` | 必須是第一則訊息。token 不放在 URL（research R-01） |
| `heartbeat` | `{}` | 學生每 10 秒送一次；老師送了也只會被忽略（FR-012、research R-04） |

不認得的 `type` 回傳 `error`（`UNKNOWN_MESSAGE`），連線不中斷。訊息由 `MessageRouter` 依 `type` 分派，
後續子功能以 `register()` 新增訊息類型（例如 `buzz.submit`），不需修改端點。

## 伺服器 → 用戶端

### `auth.ok`

```json
{ "type": "auth.ok", "payload": { "role": "STUDENT" } }
```

緊接著送出初始快照：

- 老師：目前活動存在時，送一則 `activity.state_changed` 與一則 `roster.updated`。
- 已加入的學生：送一則所屬活動的 `activity.state_changed`。

### `activity.state_changed`（FR-022；後續子功能的階段同步沿用此事件）

```json
{
  "type": "activity.state_changed",
  "payload": { "activity_id": "…", "join_code": "042917", "status": "ENDED", "version": 2 }
}
```

- **對象**：該活動的所有學生連線，以及所有老師連線。
- **觸發**：活動狀態改變時（本子功能：老師確認後建立新活動，使舊活動 `ENDED`）。
- **用戶端規則**：
  - 以 `activity_id` 為鍵分別記錄已知的 `version`，只處理**同一 `activity_id`** 中 `version`
    較新的事件；不同活動的事件互不影響。
  - 老師畫面只套用 `activity_id` 等於目前顯示活動的事件；其他活動的事件（例如建立新活動後收到的
    舊活動 `ENDED`）直接忽略。
  - 學生收到所屬活動 `status = "ENDED"` 時，5 秒內顯示「活動已結束」並回到加入畫面（AC-030）。
- **擴充**：後續子功能在 `payload` 增加欄位（例如 `phase`、`current_question`），用戶端以整份
  payload 覆蓋本地狀態。

### `roster.updated`（FR-010 ~ FR-012）

```json
{
  "type": "roster.updated",
  "payload": {
    "activity_id": "…",
    "groups": [
      { "group_id": "…", "name": "第一組", "online_count": 2, "member_nicknames": ["小明", "小華"] }
    ]
  }
}
```

- **對象**：老師連線。
- **觸發**：學生加入、換組、按下離開（立即推播，AC-014）；`PresenceSweeper` 發現有人逾時
  （最慢約 31 秒，AC-026）。
- `payload` 與 `GET /api/teacher/activities/{id}/roster` 回傳的內容相同；每次都是完整快照，用戶端
  直接取代。
- 老師畫面只套用 `activity_id` 等於目前顯示活動的 `roster.updated`，其餘忽略。

### `error`

```json
{ "type": "error", "payload": { "code": "UNKNOWN_MESSAGE", "message": "無法辨識的訊息類型。" } }
```

## 關閉代碼

| code | 情況 | 用戶端處理 |
|------|------|------------|
| 4401 | token 無效、沒有 token，或 5 秒內未送 `auth` | 清除 sessionStorage，回到角色進入畫面並顯示「身分已失效，請重新選擇角色」 |
| 4400 | 訊息不是合法 JSON 信封 | 顯示錯誤後重新連線 |
| 1000／1001 | 正常關閉、伺服器關機 | 每 2 秒嘗試重新連線，最多 5 次，失敗則顯示「與伺服器的連線中斷」 |

## Audience（推播對象）解析

`ConnectionHub.publish(event, audience)` 依 `Audience` 欄位篩選連線，所有指定的欄位都要符合：

| 欄位 | 篩選方式 |
|------|----------|
| `activity_id` | 學生連線：依 `ParticipantRegistry` 中該 token 目前所屬的活動。老師連線：一律符合（同一時間只有一場活動） |
| `role` | 依 Session 的角色 |
| `group_id` | 依 `ParticipantRegistry` 中該 token 目前所屬的組別（保留給後續子功能） |
| `session_token` | 只送給該分頁（保留給後續子功能，例如搶答結果的個人回應） |

傳送失敗的連線直接從 hub 移除，不影響其他連線。
