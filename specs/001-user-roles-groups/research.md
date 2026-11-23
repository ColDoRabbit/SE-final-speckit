# Phase 0 研究紀錄：子功能 001 使用者角色與組別

**Feature**: [spec.md](./spec.md) | **Plan**: [plan.md](./plan.md) | **Date**: 2026-11-24

使用者已指定技術棧（Python 3.11+／FastAPI／pytest、伺服器提供的 HTML＋原生 JavaScript、記憶體儲存、
WebSocket）。本文件記錄在此前提下仍需決定的設計問題。每項以「決定／理由／考慮過的替代方案」記錄。

---

## R-01 每個分頁的身分識別（FR-019）

**決定**：

- 進入角色時伺服器發給一組隨機 token（`secrets.token_urlsafe(32)`），前端存在 `sessionStorage`。
- HTTP 請求以 `Authorization: Bearer <token>` 標頭傳送；WebSocket 連線建立後的第一則訊息 `auth`
  傳送 token。不使用 cookie。
- 前端 `TabIdentity` 模組在頁面載入時以 `BroadcastChannel("tab-identity")` 詢問「是否有其他分頁正在
  使用此 token」；若有回應，表示本分頁是「複製分頁」而沿用了同一份 sessionStorage，於是清除 token、
  回到角色選擇畫面重新取得新身分。
- 已知限制：若兩個共用同一 token 的分頁在同一瞬間載入（例如瀏覽器還原工作階段），兩邊會互相回應而
  同時清除身分，兩個分頁都需重新選擇角色。這不會造成身分共用或權限外洩，在本專題的展示情境中可接受。

**理由**：

- cookie 會被同一瀏覽器所有分頁共用，無法滿足「每個分頁獨立身分」與 AC-023（老師分頁不得讓學生分頁
  取得老師權限）。`sessionStorage` 以分頁為範圍，且重新整理後保留，正好符合「同一分頁重新整理維持原
  身分」。
- 瀏覽器的「複製分頁」功能會連同 sessionStorage 一起複製，若不處理會造成兩個分頁共用身分、人數少算。
  BroadcastChannel 只在同源分頁間通訊，不需伺服器參與，能可靠偵測這種情況。
- token 放在標頭與 WebSocket 第一則訊息，不放在 URL，避免出現在伺服器存取紀錄（憲章原則 II）。

**考慮過的替代方案**：

- cookie＋分頁 ID：cookie 仍跨分頁共用，學生分頁可能夾帶老師的 cookie，違反 AC-023。
- token 放在 URL query：會寫進 log 與瀏覽器歷史。
- 伺服器以「同一 token 已有 WebSocket 連線」判定複製分頁：重新整理時舊連線尚未關閉就會誤判。

## R-02 老師管理頁面的存取控制（FR-013、FR-014、憲章原則 IV）

**決定**：`/teacher` 頁面本身只是不含任何資料的 HTML 外殼，任何人都能載入；所有管理資料只透過
`/api/teacher/*` API 與 WebSocket 事件取得，每個請求都由伺服器的 `RoleGuard` 依 token 檢查角色。
學生分頁開啟 `/teacher` 時，頁面呼叫 API 得到 403，畫面顯示「權限不足」且不顯示任何管理資料。

**理由**：身分 token 存在 sessionStorage，伺服器在一般頁面請求時看不到身分，因此無法在 HTML 層級擋人；
但資料只經由受保護的 API 取得，即使學生修改前端也拿不到管理資料，符合「不可依賴前端隱藏」。

**考慮過的替代方案**：以 cookie 讓伺服器在頁面層級擋人——與 R-01 衝突。

## R-03 即時通訊：單一 WebSocket 與可擴充的事件機制

**決定**：

- 每個分頁只開一條 WebSocket（`/ws`），訊息格式統一為 JSON 信封
  `{"type": "...", "payload": {...}}`。
- 伺服器端分三層：
  - `RealtimeGateway`：FastAPI WebSocket 端點，負責 `auth` 驗證、連線註冊、收發 JSON。
  - `MessageRouter`：依 `type` 把用戶端訊息分派給已註冊的處理器（本子功能只註冊 `heartbeat`）。
  - `ConnectionHub`：實作 `EventPublisher` 介面，依 `Audience`（活動、角色、組別或單一 session）
    推播伺服器事件。
- 業務服務只依賴 `EventPublisher` 介面發布事件，不直接碰 WebSocket。
- 活動狀態變化一律以通用事件 `activity.state_changed` 推播，內容為活動狀態快照並附遞增的 `version`。
  FR-022 的「活動已結束」通知就是 `status = ENDED` 的這個事件。

**理由**（對應使用者要求「推播階段變化給所有使用者的機制要能讓後續子功能沿用」）：

- 後續「活動階段同步」只需在 `Activity` 加入更多欄位（如目前階段、目前題目），沿用同一事件與
  `version`，用戶端以「版本較新就整個覆蓋」處理，不需新增推播管道。
- 後續「即時搶答」只需在 `MessageRouter` 註冊 `buzz.submit` 處理器，並用 `EventPublisher` 推播結果，
  不需修改 WebSocket 端點。
- 服務層只依賴介面，單元測試可用假的 publisher 驗證「發布了哪些事件」。

**考慮過的替代方案**：

- 每種用途各開一條 WebSocket：連線數倍增，且難以保證事件順序。
- Server-Sent Events＋HTTP POST：只能單向推播，後續搶答需要低延遲的雙向傳送。
- 直接使用 Socket.IO 等函式庫：需要額外的前端函式庫，與「不使用前端建置工具」的方向不符，且原生
  WebSocket 已足夠。

## R-04 在線判定與 heartbeat（FR-012、FR-021、SC-004）

**決定**：

- 在線條件：`leftAt` 為空，且 `now - lastSeenAt <= 30 秒`。
- 學生分頁每 10 秒經 WebSocket 送 `heartbeat`；加入、heartbeat、WebSocket 驗證成功時都更新
  `lastSeenAt`。
- WebSocket 斷線本身不改變在線狀態（避免重新整理時人數閃爍），一律交由逾時判定。
- 背景工作 `PresenceSweeper` 每 1 秒檢查一次逾時；有人從「在線」變成「離線」時推播 `roster.updated`
  給該活動的老師。
- 加入、換組、按下「離開活動」時立即推播 `roster.updated`。

**理由**：

- 10 秒間隔在 30 秒逾時內可容許遺失 2 次 heartbeat，避免誤判。
- 推播即時（遠小於 5 秒）；關閉分頁最慢約 30＋1 秒即反映，符合 35 秒（AC-026）。
- 以 `Clock` 介面取得時間，測試可注入假時鐘，直接驗證「第 30 秒仍在線、第 31 秒離線」的邊界，
  不需真的等待。

**考慮過的替代方案**：

- WebSocket 一斷線就立即判定離線：重新整理會造成人數短暫減少。
- 老師端輪詢：使用者已指定以 WebSocket 推播。

## R-05 伺服器時間與後續「最快送出者勝」（憲章原則 IV）

**決定**：所有時間判定都由伺服器的 `Clock` 介面提供：`now()` 回傳 UTC 時間，`monotonic()` 回傳
單調遞增秒數。逾時與判定使用 `monotonic()`，顯示用時間使用 `now()`。
uvicorn 固定以單一 worker 執行，所有狀態變更都在同一個 asyncio 事件迴圈中進行。服務方法為同步且不含
`await`，在單一事件迴圈中天然不可分割，因此本子功能**不使用** `asyncio.Lock`；實作時讀取與寫入之間
不得插入 `await`。後續若在讀取與寫入之間加入非同步 I/O（例如 Google Sheets），再以每個活動一把
`asyncio.Lock` 保護。

**理由**：

- 記憶體儲存只能有一個行程，多 worker 會各自擁有一份狀態。
- 後續搶答的「最快送出者勝」只要在同步的處理器中依伺服器收到訊息的順序與 `monotonic()` 判定，就能
  保證公平且不受用戶端時鐘影響，不需重構。
- `monotonic()` 不受系統時間調整影響。

**考慮過的替代方案**：

- 相信用戶端時間戳記：可被竄改，違反憲章原則 IV。
- 現在就加 `asyncio.Lock`：同步方法不會被打斷，加鎖只增加複雜度，且容易誤在鎖內 `await`。

## R-06 設定與機敏資料（憲章原則 II、FR-002）

**決定**：

- 以 `pydantic-settings` 的 `Settings` 類別從環境變數與 `.env` 讀取 `TEACHER_PASSCODE`、`APP_HOST`
  （預設 `127.0.0.1`）、`APP_PORT`（預設 `8000`）。
- `APP_HOST` 只接受 `127.0.0.1`、`localhost` 或 `::1`，其他值啟動時報錯。
- `TEACHER_PASSCODE` 未設定時伺服器仍可啟動，但老師進入時回傳「系統尚未設定老師通行碼」（FR-002）。
- 比對通行碼使用 `secrets.compare_digest`；log 永不輸出通行碼與 token。
- repo 提供 `.env.example`（值為 `CHANGE_ME`），`.env` 已列入 `.gitignore`。

**理由**：符合憲章原則 II；啟動時限制監聽位址，確保只在本機執行（使用者要求）。

**考慮過的替代方案**：直接讀 `os.environ`——缺少型別驗證與 `.env` 支援。

## R-07 輸入驗證與錯誤訊息（憲章原則 I）

**決定**：

- 兩層驗證：
  - FastAPI／Pydantic 請求模型檢查型別與必填欄位。
  - `InputValidator` 檢查業務規則：組別數 2～20、名稱 1～20 字、組別名稱不分大小寫不重複、暱稱
    1～20 字、活動代碼為 6 碼數字。
- 所有錯誤統一以 `DomainError.of(code, details)` 建立：`message`（繁體中文）與 `http_status` 依
  `ErrorCode` 查表、固定不變，因情況而異的說明放在 `details`。全域例外處理器把它轉成
  `{"error": {"code", "message", "details"}}`。
- Pydantic 預設的英文 422 錯誤同樣由自訂處理器轉為繁體中文訊息。
- 前端一律顯示 `message`，不得無訊息失敗。

**理由**：使用者看到的訊息要清楚、可理解且為繁體中文；穩定的 `code` 讓測試不必比對文字。

**考慮過的替代方案**：直接回傳 Pydantic 預設錯誤——英文且偏技術細節。

## R-08 活動代碼產生（FR-004）

**決定**：以 `secrets.randbelow(10**6)` 產生、補零成 6 碼；與「本次伺服器執行期間已用過的代碼集合」
比對，重複就重抽。最多重試 50 次，失敗時回傳錯誤（理論上不會發生）。

**理由**：一場課最多數十場活動，碰撞機率極低；集合比對保證唯一。

## R-09 測試策略（憲章原則 III）

**決定**：

- **單元測試**（`tests/unit/`）：`InputValidator`、`Activity` 狀態判斷、`MembershipService`
  在線判定（假時鐘）、`ActivityService` 建立與結束舊活動（假 publisher）。
- **整合測試**（`tests/integration/`）：以 FastAPI `TestClient` 測 HTTP API 與 `websocket_connect`，
  每條 AC 至少一個測試，測試名稱含 AC 編號（例如 `test_ac_022_three_tabs_same_group_count_three`）。
- **契約測試**（`tests/contract/`）：驗證 [contracts/](./contracts/) 定義的回應欄位與錯誤碼。
- **前端純邏輯測試**（`tests/frontend/*.test.mjs`）：以 Node.js 內建的 `node --test` 測試
  `tab_identity.js`、`realtime_client.js`、`view_state.js` 這些不碰 DOM 的模組（以假物件注入）。
- **未授權請求**：每個受保護端點都以參數化測試驗證「沒有 token → 401」與「錯誤角色 → 403」
  （憲章原則 IV）。
- **SC-003**：以 40 個 token 模擬 40 名學生分散 6 組，比對人數。
- **進行中／已結束的狀態**：開始與結束活動屬於後續子功能，測試透過 repository 夾具直接設定。
- **單一測試指令**：`python -m pytest`。前端測試由 `tests/frontend/test_node_suite.py` 以
  `subprocess` 呼叫 `node --test` 執行，Node.js 缺少或版本過舊時測試失敗並顯示原因，因此一個指令就能
  跑完全部測試（憲章原則 III）。

**理由**：每個功能都有正常與邊界案例；AC 編號可追溯（憲章原則 VI）。

## R-10 圖表與程式一致性驗證（憲章原則 VIII）

**決定**：

- 實作階段提供 `scripts/verify_diagrams.py`，**雙向**比對。圖表已改用與程式相同的 snake_case 方法與
  屬性名稱，兩邊直接比對，不需轉換。
  - **類別圖 → 程式**：`diagrams/001-class.puml` 中每個 class、enum、interface 及其方法，都必須存在於
    `src/quiz_app/` 對應的 Python 類別。
  - **程式 → 類別圖**：`domain`、`services`、`repositories`、`realtime`、`infra` 套件中每個公開類別
    （名稱不以 `_` 開頭的 class、Enum、Protocol）及其公開方法，都必須出現在類別圖。
  - **組件圖**：每個組件都有 plan.md「圖表與程式對應」表中的檔案。
- **不在比對範圍內**（純框架組裝或型別輔助，沒有設計上的意義）：
  - `main.py`（`create_app`、`AppContainer`）、`__main__.py`
  - `api/schemas.py`（Pydantic 模型，內容由 contracts 定義）與 `api/deps.py`
  - 型別別名 `MessageHandler`、`SnapshotProvider`

  controllers 仍由組件圖的比對涵蓋。
- 所有模組層級的業務邏輯都必須放在類別中（例如 `GroupRosterEntry.from_activity`、`DomainError.of`），
  不得以自由函式存在，否則無法在類別圖中表示。
- **名稱對應規則**：
  - 類別圖的私有成員 `- name` 對應程式的 `_name`；公開成員 `+ name` 對應同名、不以 `_` 開頭的成員。
  - Enum 成員名稱雙向比對。
  - `__dunder__` 方法（含 dataclass 自動產生的方法）不比對。
  - 程式中的私有成員只在類別圖列出時才比對；私有的模組常數（例如 `_ERROR_SPECS`）不比對。
  - pydantic 驗證器不得以 `_` 開頭（pydantic 會把底線開頭的類別屬性當成私有屬性），因此
    `Settings.validate_app_host` 以公開成員列在類別圖中。
- 時序圖的呼叫順序以整合測試覆蓋。
- 不一致時腳本列出差異並以非零代碼結束。

**理由**：讓「程式與圖表完全一致」（憲章原則 VIII）成為可重複執行的檢查；只檢查單一方向會漏掉
「程式中多出、圖表沒有」的元素。

## R-11 為後續子功能預留的擴充點

| 後續子功能 | 預留做法（本子功能不實作） |
|------------|------------------------------|
| Google Sheets 匯入／匯出 Guided Notes | 預留 `integrations/` 套件。以 `GuidedNotesGateway` 介面隔離外部 API，憑證路徑由 `.env` 提供；解析時依內容標記定位（憲章原則 V）。 |
| 即時搶答、最快送出者勝 | 在 `MessageRouter` 註冊 `buzz.submit`；依 R-05 的鎖與 `monotonic()` 判定；以 `EventPublisher` 推播結果。 |
| 所有使用者的活動階段同步 | 擴充 `Activity` 欄位，沿用 `activity.state_changed` 與 `version`（R-03）。 |
