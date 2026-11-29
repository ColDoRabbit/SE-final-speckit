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

### `buzz.progress`（新增；學生，依組別）

```json
{
  "type": "buzz.progress",
  "payload": {
    "activity_id": "…",
    "version": 2,
    "questions": [
      { "number": 1, "blank_labels": [1, 2], "submitted": true },
      { "number": 2, "blank_labels": [null], "submitted": false }
    ]
  }
}
```

- 推播對象：`Audience(activity_id, role=STUDENT, group_id)`；**每一組只收到自己組別的內容**（2026-11-29 修正，
  research R-37）。
- 每題**只含題號、子填空編號與本組是否已送出（`submitted`）**；外層另有同步用的 `activity_id` 與組別專屬的
  `version`。不含任何答案、題型、組別 id、暱稱、session，也不含其他組是否作答、是否已被搶答或由哪一組搶到
  （spec FR-012、FR-013，research R-25）。
- 時機：開始搶答時對每一組各送一次；**只有本組送出時**才送給本組（其他組送出時，本組不會收到任何事件）；學生
  連線時，若所屬活動進行中或已結束，作為初始快照送出（只含自己的組別）。

### `buzz.board`（新增；老師）

- 推播對象：`Audience(role=TEACHER)`。
- 內容：`groups`（該活動所有組別的 `group_id` 與 `name`，依建立順序，含尚未送出的組別）；每題的題號、題型、
  子填空編號、是否已被搶答、搶答成功的組別名稱、`winner`（第一筆作答），以及 `submissions`（依伺服器收到順序
  排列的所有作答：組別、暱稱、答案、伺服器收到時間、`sequence`、`is_winner`），與 `GET /api/teacher/buzz/board`
  的 `board` 相同（不含 `activity` 欄位）。
- 時機：開始搶答、每一筆有效作答（不論是否搶答成功）；老師連線時作為初始快照送出。

## version 規則（沿用 001）

- `activity.state_changed` 使用活動的 `version`；`buzz.board` 使用作答總覽的 `version`（開始搶答時為 1，每一筆
  有效作答加 1）；`buzz.progress` 使用組別專屬的 `version`（開始搶答時為 1，只在本組送出時加 1，research R-37），
  學生無法從版本號推算其他組的作答次數。
- 用戶端以 `activity_id` 為鍵，分別記錄兩種 version，只套用**較新**的事件；HTTP 回應（例如送出答案的 `version`、
  `GET /api/buzz/sheet`）也套用同一規則，推播與回應先後顛倒時畫面不會倒退。
