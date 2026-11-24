# 資料模型：子功能 001 使用者角色與組別

**Feature**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md) | **類別圖**: `diagrams/001-class.puml`

所有資料只存在伺服器記憶體，伺服器重新啟動後全部清空（spec Assumptions）。
類別、屬性與方法名稱與 `diagrams/001-class.puml` 完全一致，程式中以相同名稱實作（research R-10）。

## 列舉

### Role

| 值 | 說明 |
|----|------|
| `TEACHER` | 老師，可使用管理功能（FR-001） |
| `STUDENT` | 學生，只能加入組別（FR-001、FR-013） |

### ActivityStatus

| 值 | 說明 | 可加入（FR-015） | 鎖定組別（FR-017） |
|----|------|:---:|:---:|
| `PREPARING` | 準備中，建立時的初始狀態 | ✔ | ✘ |
| `IN_PROGRESS` | 進行中（由後續子功能切換） | ✔ | ✔ |
| `ENDED` | 已結束 | ✘ | — |

## 實體

### Session（分頁身分）

| 欄位 | 型別 | 規則 |
|------|------|------|
| `token` | `str` | `secrets.token_urlsafe(32)`；唯一；不得寫入 log（憲章原則 II） |
| `role` | `Role` | 建立後不變 |
| `created_at` | `datetime` | UTC，由 `Clock.now()` 提供 |

- 一個瀏覽器分頁對應一個 Session（FR-019、research R-01）。
- 老師 Session 只有在通行碼正確時才會建立（FR-002）。

### Activity（活動）

| 欄位 | 型別 | 規則 |
|------|------|------|
| `activity_id` | `str` | UUID4 字串 |
| `join_code` | `str` | 6 碼數字字串（可有前導 0），在本次伺服器執行期間唯一（FR-004） |
| `status` | `ActivityStatus` | 初始為 `PREPARING` |
| `version` | `int` | 初始為 1；每次狀態變更加 1；作為 `activity.state_changed` 事件的版本（research R-03） |
| `created_at` | `datetime` | UTC |
| `groups` | `list[Group]` | 2～20 個，建立後不可增刪（spec Assumptions） |

**方法**：

- `find_group_by_name(name)`：先套用 `InputValidator.normalize_name`，再以不分大小寫的方式比對（FR-007）。
- `is_joinable()`：`status` 為 `PREPARING` 或 `IN_PROGRESS` 時回傳 `True`。
- `is_group_locked()`：`status` 為 `IN_PROGRESS` 時回傳 `True`。
- `end()`：把 `status` 設為 `ENDED` 並將 `version` 加 1；已是 `ENDED` 時不做任何事。
- `to_state_payload()`：回傳 `{activity_id, join_code, status, version}`，後續子功能可擴充欄位。

**不變條件**：同一時間最多只有一個 `status != ENDED` 的 Activity（FR-003）。

### Group（組別）

| 欄位 | 型別 | 規則 |
|------|------|------|
| `group_id` | `str` | UUID4 字串 |
| `name` | `str` | 去除前後空白後 1～20 字；同一活動內不分大小寫唯一（FR-005） |

### Participant（學生參與者）

| 欄位 | 型別 | 規則 |
|------|------|------|
| `session_token` | `str` | 對應 Session；一個 token 最多一筆 Participant |
| `nickname` | `str` | 去除前後空白後 1～20 字；**不**檢查重複（FR-016） |
| `activity_id` | `str` | 所屬活動 |
| `group_id` | `str` | 所屬組別；同一時間只屬於一組（FR-009） |
| `joined_at` | `datetime` | UTC；首次加入與每次重新加入（含換組、離開後再加入）時都更新為當下時間；組別列表依此排序暱稱 |
| `last_seen` | `float` | `Clock.monotonic()` 秒數；在加入、heartbeat、WebSocket 驗證時更新 |
| `left_at` | `datetime \| None` | 按下「離開活動」時設定；重新加入時清除（FR-021） |

**方法**：`is_online(now_monotonic, timeout_seconds)` 在 `left_at is None` 且
`now_monotonic - last_seen <= timeout_seconds` 時回傳 `True`。逾時秒數為
`PRESENCE_TIMEOUT_SECONDS = 30`（FR-012）。

### GroupRosterEntry（組別列表項目，唯讀投影）

| 欄位 | 型別 | 說明 |
|------|------|------|
| `group_id` | `str` | |
| `name` | `str` | |
| `online_count` | `int` | 該組在線人數，0 人組也列出（FR-010、AC-013） |
| `member_nicknames` | `list[str]` | 在線成員暱稱，依 `joined_at` 排序；可有相同暱稱（AC-028） |

**靜態方法**：`GroupRosterEntry.from_activity(activity, online_participants) -> list[GroupRosterEntry]`
依組別建立順序產生列表。`ActivityService.get_roster` 與 `MembershipService` 推播的 `roster.updated`
都使用它，確保兩者內容一致（contracts/websocket.md）。

### ValidationError／DomainError（錯誤）

| 類別 | 欄位 | 說明 |
|------|------|------|
| `ValidationError` | `field: str`, `message: str` | 單一欄位的驗證錯誤，`message` 為繁體中文 |
| `ErrorCode` | 列舉，16 個值 | contracts 錯誤碼表的 15 個代碼，加上 WebSocket 的 `UNKNOWN_MESSAGE` |
| `DomainError` | `code: ErrorCode`, `message: str`, `http_status: int`, `details: list[ValidationError]` | 業務錯誤；只能以 `DomainError.of(code, details)` 建立，`message` 與 `http_status` 依 `code` 查表而定；錯誤碼見 [contracts/http-api.md](./contracts/http-api.md#錯誤碼) |

## 狀態轉換

```text
           create_activity()
                 │
                 ▼
          ┌────────────┐   （後續子功能：開始活動）   ┌─────────────┐
          │ PREPARING  │ ───────────────────────────▶ │ IN_PROGRESS │
          └────────────┘                              └─────────────┘
                 │  老師確認後建立新活動（FR-003）          │
                 │  （後續子功能：結束活動）                │
                 ▼                                           ▼
          ┌──────────────────────────────────────────────────────┐
          │                        ENDED                         │
          └──────────────────────────────────────────────────────┘
```

- 每次轉換都把 `version` 加 1，並推播 `activity.state_changed` 給該活動所有連線（FR-022）。
- 本子功能只實作 `PREPARING → ENDED` 與 `IN_PROGRESS → ENDED`（透過建立新活動觸發）；
  `PREPARING → IN_PROGRESS` 由後續子功能實作，測試以夾具直接設定狀態（research R-09）。

### Participant 的在線狀態

```text
 join_group() ──▶ 在線 ──(按下離開：left_at 設定)──▶ 離線
                   │  ▲
  (last_seen 逾 30 秒)  │ (重新 join_group：清除 left_at、更新 last_seen)
                   ▼  │
                  離線 ─┘
```

## 驗證規則總表

| 規則 | 來源 | 錯誤碼 |
|------|------|--------|
| 組別數 2～20 | FR-005 | `INVALID_GROUPS` |
| 組別名稱去除前後空白後 1～20 字 | FR-005 | `INVALID_GROUPS` |
| 組別名稱不分大小寫不重複 | FR-005 | `INVALID_GROUPS` |
| 活動代碼為 6 碼數字 | FR-006 | `INVALID_JOIN_CODE` |
| 暱稱去除前後空白後 1～20 字 | FR-016 | `INVALID_NICKNAME` |
| 組別必填 | FR-008 | `GROUP_REQUIRED` |

## 儲存庫（記憶體）

| 類別 | 內部結構 | 說明 |
|------|----------|------|
| `SessionStore` | `dict[str, Session]`（key：token） | |
| `ActivityRepository` | `dict[str, Activity]`（key：activity_id）、`dict[str, str]`（join_code → activity_id）、`set[str]`（用過的代碼） | `find_current_activity()` 回傳唯一一個未結束的活動 |
| `ParticipantRegistry` | `dict[str, Participant]`（key：session_token） | |

所有寫入都在單一 asyncio 事件迴圈中進行。服務方法為同步且不含 `await`，天然不可分割，因此不使用
`asyncio.Lock`；讀取與寫入之間不得插入 `await`（research R-05）。
