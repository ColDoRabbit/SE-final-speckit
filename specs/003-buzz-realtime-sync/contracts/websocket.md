# WebSocket 契約：子功能 003 搶答流程與即時同步

沿用 [001 的 WebSocket 契約](../../001-user-roles-groups/contracts/websocket.md)：連線、`auth`、heartbeat、信封
`{ "type", "payload" }`、關閉代碼與 `Audience` 解析都不變。學生送出答案走 HTTP（research R-22），**不新增**
用戶端 → 伺服器的訊息；001 預留的 `buzz.submit` 不使用。

## 伺服器 → 用戶端

### `activity.state_changed`（001；新增欄位）

```json
{
  "type": "activity.state_changed",
  "payload": { "activity_id": "…", "join_code": "042917", "status": "ENDED", "version": 3, "results_available": true }
}
```

- 推播對象：`Audience(activity_id)`（老師與該活動所有學生）。時機：開始搶答、結束搶答、因建立新活動而結束。
- `results_available`：已結束且曾開始搶答。學生畫面為 `true` 時切換為搶答結果，`false` 時沿用 001 的「活動已
  結束」並回到加入畫面（spec FR-004）。

### `buzz.progress`（新增；學生）

```json
{
  "type": "buzz.progress",
  "payload": {
    "activity_id": "…",
    "version": 4,
    "questions": [
      { "number": 1, "blank_labels": [1, 2], "taken": true, "winner_group_name": "第一組" }
    ]
  }
}
```

- 推播對象：`Audience(activity_id, role=STUDENT)`；所有組別收到相同內容。
- 每題**只含題號、子填空編號、是否已被搶答、搶答成功的組別名稱**；外層另有同步用的 `activity_id` 與 `version`。
  不含任何答案、題型、組別 id、暱稱或 session
  （spec FR-012、research R-25）。
- 時機：開始搶答、每次有組別搶答成功；學生連線時，若所屬活動進行中或已結束，作為初始快照送出。

### `buzz.board`（新增；老師）

- 推播對象：`Audience(role=TEACHER)`。
- 內容：`groups`（該活動所有組別的 `group_id` 與 `name`，依建立順序，含尚未搶到題目的組別）；每題的題號、題型、
  子填空編號、是否已被搶答、搶到的組別名稱，再加 `winner`（組別、暱稱、答案、伺服器收到時間、`sequence`），與
  `GET /api/teacher/buzz/board` 的 `board` 相同（不含 `activity` 欄位）。
- 時機與 `buzz.progress` 相同；老師連線時作為初始快照送出。

## version 規則（沿用 001）

- `activity.state_changed` 使用活動的 `version`；`buzz.progress`／`buzz.board` 使用作答總覽的 `version`（開始搶答時
  為 1，每次搶答成功加 1）。
- 用戶端以 `activity_id` 為鍵，分別記錄兩種 version，只套用**較新**的事件；HTTP 回應（例如送出答案的 `version`、
  `GET /api/buzz/sheet`）也套用同一規則，推播與回應先後顛倒時畫面不會倒退。
