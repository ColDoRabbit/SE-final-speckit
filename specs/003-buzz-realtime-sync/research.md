# Research：子功能 003 搶答流程與即時同步

本文件記錄 Phase 0 的技術決策。編號接續 001（R-01 ~ R-11）與 002（R-12 ~ R-21），從 R-22 開始。
001、002 的決策（token、錯誤格式、單一事件迴圈、測試策略、圖表驗證、快取設定等）全部沿用，這裡只寫新增或
調整的部分。

**2026-11-29 需求修正**：spec Clarifications Session 2026-11-29 改為「學生在搶答結束前看不到其他組的任何作答
狀況、已被搶答的題目仍可送出」。決策與理由見 [R-37](#r-37-需求修正學生看不到其他組的作答狀況2026-11-29)
（004 已使用 R-31 ~ R-36，因此接續為 R-37）；R-23 ~ R-25、R-28、R-29 中受影響的內容已就地改為新設計。

## R-22 學生送出答案的通道：HTTP POST（不使用 WebSocket `buzz.submit`）

**決定**：學生以 `POST /api/buzz/answers` 送出答案；伺服器在同一個請求中完成驗證、判定與保存，HTTP 回應告訴
送出者結果，再以 WebSocket 推播通知其他人（R-24）。001 在 `MessageRouter` 預留的 `buzz.submit` 不使用。

**比較**：

| 項目 | HTTP POST＋推播（採用） | WebSocket `buzz.submit`（001 預留） |
|------|------------------------|--------------------------------------|
| 判定公平性 | 端點為 `async def`，服務方法同步、不含 `await`，依事件迴圈處理順序判定（R-23） | 相同 |
| 送出者得知結果 | HTTP 回應直接帶狀態碼與結果 | 需另外定義 `buzz.ack`／`error` 事件，並以請求編號對應是哪一次送出 |
| 錯誤格式 | 沿用 001 的 `{error: {code, message, details}}` 與 HTTP 狀態，前端 `api_client.showError` 直接顯示 | 需在 `error` 事件中重現 `details`，前端另寫一套處理 |
| 權限檢查 | 沿用 `RoleGuard`／`student_session` 相依，與其他 API 相同 | 需在 handler 內自行檢查 |
| WebSocket 斷線時 | 仍可送出；畫面以 HTTP 回應更新 | 送不出去，需等待重連 |
| 測試 | `TestClient` 與 `httpx.AsyncClient` 可直接測，含併發測試（R-23） | 需建立 WebSocket 連線收發訊息，併發測試較難寫 |
| 延遲 | 每次多一次 HTTP 交握（本機約 1 毫秒） | 少一次交握 |

**理由**：本機環境下延遲差異可忽略；HTTP 讓錯誤處理、權限與測試完全沿用 001、002 的既有做法，送出者的結果
也最明確。001 R-11 把 `buzz.submit` 列為「可行的擴充點」，不是限制；不使用它不需修改 001 的程式。

**考慮過的替代方案**：WebSocket `buzz.submit`——見上表，主要成本在錯誤回報與測試。

## R-23 「最快送出者勝」的不可分割判定（FR-008、FR-009、FR-010）

**決定**：

- 沿用 001 R-05：uvicorn 單一 worker、單一事件迴圈。`BuzzService.submit` 為**同步方法、不含 `await`**，從讀取
  作答紀錄、檢查「本組已送出」、驗證答案到寫入 `BuzzBoard`，中間沒有任何讓出執行權的點，
  因此在事件迴圈中天然不可分割，不需要鎖。
- 端點為 `async def`（001 deps 的規定：同步端點會被丟到執行緒池，破壞上述前提），端點內直接呼叫同步的
  `submit`，不在呼叫前後插入 `await`。
- 「伺服器收到的順序」＝事件迴圈處理請求的順序。`BuzzBoard` 以遞增的 `sequence` 記錄每一筆有效作答
  （包括未搶答成功的作答），`received_at` 取自伺服器 `Clock.now()`；前端傳來的任何時間欄位都不接受（請求模型
  不含時間欄位）。
- 判定規則（`BuzzBoard.record`，2026-11-29 修正，R-37）：同組已送出這一題 → `ALREADY_SUBMITTED`（FR-009），
  不保存；否則依收到順序加入該題的作答清單（FR-010）。每題的第一筆即搶答成功（FR-008），之後收到的作答不會
  改變搶答成功的組別。

**驗證**：

- 單元測試：`inspect.iscoroutinefunction(BuzzService.submit)` 與 `BuzzBoard.record` 必須為 `False`，防止日後有人
  加入 `await` 而破壞不可分割性。
- 併發測試：以 `httpx.AsyncClient(transport=ASGITransport(app))` 搭配 `asyncio.gather` 讓 6 組**同時**送出同一題，
  重複 20 輪（SC-002）：每輪 6 個都是 200 且回應內容相同（除 `version` 外），`sequence` 互不重複；`sequence` 最小
  的組為搶答成功，老師總覽的排列順序與 `sequence` 一致，結束後的搶答結果顯示同一組。同組多名學生同時送出時，
  恰好一個 200、其餘為 409 `ALREADY_SUBMITTED`，該組只有一筆作答（AC-012）。
  `TestClient` 會依序送出請求，無法測併發，因此這兩個測試使用非同步用戶端。

**理由**：與 001 的設計一致、程式最簡單；鎖只會增加死結與漏解鎖的風險。

**考慮過的替代方案**：每個活動一把 `asyncio.Lock`——只有在判定中需要 `await`（例如寫入外部服務）時才需要；
本子功能不寫回試算表，保留給 004 視需要使用。

## R-24 推播：沿用 `activity.state_changed` 與 version 規則，新增兩種搶答事件

**決定**：

| 事件 | 對象（`Audience`） | 內容 | 時機 |
|------|--------------------|------|------|
| `activity.state_changed`（001） | `Audience(activity_id)`：老師與該活動所有學生 | 001 的欄位，**新增** `results_available` | 開始搶答、結束搶答、因建立新活動而結束 |
| `buzz.progress`（新增；2026-11-29 改為依組別，R-37） | `Audience(activity_id, role=STUDENT, group_id)`：只送給該組的學生 | 本組每題的題號、子填空編號、本組是否已送出（`submitted`）；**不含任何答案，也不含其他組的任何資訊** | 開始搶答時對每一組各送一次；某組送出後只送給該組；學生連線時的初始快照（只含自己的組） |
| `buzz.board`（新增） | `Audience(role=TEACHER)` | 所有組別（`group_id`、名稱）；每題的題號、題型、子填空編號、搶答成功的組別，以及依收到順序排列的所有作答（組別、送出者暱稱、答案、伺服器收到時間、`sequence`、是否搶答成功） | 開始搶答、每筆有效作答；老師連線時的初始快照 |

- **version 規則沿用 001**：`activity.state_changed` 使用 `Activity.version`；`buzz.board` 使用 `BuzzBoard.version`
  （開始搶答時為 1，每筆有效作答加 1）；`buzz.progress` 使用組別專屬的 `BuzzBoard.group_version(group_id)`（開始
  搶答時為 1，**只在本組送出時**加 1，R-37）。用戶端以 `activity_id` 為鍵記錄已知的 version，只套用**較新**的
  事件，避免推播與 HTTP 回應的先後顛倒時畫面倒退。
- 學生事件依組別產生（2026-11-29 修正，R-37）：`to_progress_payload(group_id)` 只描述該組自己的作答狀況，因此
  每一組收到的內容不同，推播對象必須帶 `group_id`；其他組送出時，本組不會收到任何事件，從推播的有無與時機都
  看不出其他組是否作答。
- 連線初始快照（001 `RealtimeGateway.add_snapshot_provider`）：在 `main.py` 註冊；活動進行中或已結束時，學生
  收到自己組別的 `buzz.progress`、老師收到 `buzz.board`，重新整理或斷線重連後畫面立即正確（FR-003、AC-022）。
- `activity.state_changed` 的 `results_available`：活動為「已結束」且曾經開始搶答（`started_at` 不為空）時為
  `true`。學生等待畫面依此決定顯示搶答結果，或沿用 001 回到加入畫面（FR-004、AC-025、AC-026）。

**理由**：001 R-03 預留「後續子功能擴充 `to_state_payload` 欄位、沿用 version」；兩種搶答事件分開，讓「學生
收到的事件一定不含答案」可以直接以事件類型檢查。

## R-25 資料可見性由伺服器把關（FR-012 ~ FR-015；憲章原則 IV）

**決定**：

- **學生在搶答進行中拿不到任何答案內容，包括自己組的答案**（plan 輸入的要求，spec Clarifications 2026-11-25）。
- **學生在搶答進行中也拿不到其他組的任何作答狀況**（spec Clarifications 2026-11-29，R-37）：不提供其他組是否
  作答、某題是否已被搶答、由哪一組搶到。原本每題的 `taken`、`winner_group_name` 已移除；每題只有 `number`、
  `blank_labels`（子填空編號：作答表要知道題組有幾個輸入欄位，屬於題目結構、不是答案）與 `submitted`（本組是否
  已送出）。外層的 `activity_id`、`version`（組別專屬，R-24）只用於版本比對，作答表另加 `status` 與
  `own_group_name`。題型（可由 `blank_labels` 看出）與組別 id 不提供（`/speckit-analyze` I2 修正）。
- 三種內容由 `BuzzBoard` 的三個方法產生，欄位以白名單組成，不從完整資料刪減：
  `to_progress_payload(group_id)`（學生，進行中，只含該組）、`to_board_payload()`（老師）、`to_result_payload()`
  （結束後，學生與老師都可看，只含搶答成功的作答）。
- 送出答案成功時，HTTP 回應只回 `{question_number, status: "SUBMITTED", version}`，不回傳答案；不論是否搶答
  成功，回應的欄位與值都相同（`version` 為組別專屬），學生無法從回應判斷搶答成敗（FR-011）。
- 搶答結束前，學生要求結果 → 409 `RESULTS_NOT_AVAILABLE`；學生要求老師總覽 → 403 `FORBIDDEN`（`RoleGuard`）。
  API 不提供「指定組別」的查詢參數，學生無法要求其他組的任何資料（AC-005）。
- **測試**：以遞迴掃描檢查學生收到的所有推播與 API 回應（`buzz.progress`、作答表、送出回應、錯誤回應、
  `/api/sessions/me`）中沒有 `answers`、`text`、`answer` 欄位，且測試中送出的唯一標記字串（例如
  「ANSWER-MARKER-第二組」）不出現在任何學生端資料中；搶答結束後結果才出現該字串。
- **測試（2026-11-29 新增，R-37）**：學生端資料不得出現 `taken`、`winner_group_name`、`submissions` 欄位或其他組的
  組別名稱；第二組送出後，第一組學生的連線收不到任何事件，第一組的作答表（含 `version`）與第二組送出前完全相同；
  搶答成功與未搶答成功的組收到的送出回應，除題號與組別專屬的 `version` 外完全相同。

## R-26 活動階段、結束後的畫面與 001 的調整（FR-001 ~ FR-004、FR-016）

**決定**：

- `Activity`（001）新增 `started_at: datetime | None` 與 `start(now)`（`now` 為伺服器 `Clock.now()`）：`PREPARING → IN_PROGRESS`、記錄 `started_at`、
  `version + 1`；結束沿用 001 的 `end()`。新增 `results_available()`：`status == ENDED and started_at is not None`，
  並加入 `to_state_payload()`。
- `ActivityService`（001）新增 `start_buzz(session)`、`end_buzz(session)`：檢查順序為老師角色 → 有目前活動
  （`NO_CURRENT_ACTIVITY`）→ 階段（開始需 PREPARING，否則 `BUZZ_ALREADY_STARTED`；結束需 IN_PROGRESS，否則
  `ACTIVITY_NOT_IN_PROGRESS`）→ 開始時需已匯入題目（`QUESTIONS_NOT_IMPORTED`）。開始時以題目清單與組別建立
  `BuzzBoard`，存入 `BuzzRepository`，再推播 `activity.state_changed` 與 `buzz.progress`／`buzz.board`。
- 001 的 `create_activity` 結束舊活動時，若舊活動曾開始，`activity.state_changed` 的 `results_available` 自然為
  `true`，學生改看結果（AC-026）；不需修改 001 的建立流程。
- **老師結束後看結果**（FR-016）：001 的 `GET /api/teacher/activity` 只回傳未結束的活動，維持不變；新增
  `ActivityRepository.find_latest_activity()`（建立順序最後一場），`GET /api/teacher/buzz/board` 回傳最近一場
  活動的總覽與階段。老師畫面在沒有目前活動時，若最近一場活動有結果，就顯示結果，直到建立新活動。
- **學生等待畫面**（001 FR-022 的調整）：`view_state.js` 的 `waitingViewReaction` 新增回傳
  `"show_results"`（ENDED 且 `results_available`）；001 的 `"show_ended_and_return"` 保留給準備中就結束的活動。
  001 的相關測試同步更新，AC-030（001）的情境（準備中就結束）結果不變。

## R-27 搶答結果供 004 直接沿用

**決定**：

- `BuzzBoard` 在活動結束後仍保存在 `BuzzRepository`（以 `activity_id` 為鍵，伺服器重新啟動前不刪除）。
- `BuzzBoard.results() -> list[QuestionResult]`：依題目順序，每題一筆 `QuestionResult`（題號、題型、子填空編號、
  搶答成功的 `Submission` 或 `None`）。`Submission.answers` 為 `list[BlankAnswer]`，`BlankAnswer.label` 與 002
  `Blank.label` 相同（單題為 `None`、題組為 1..n），因此 004 可以直接以 `(question_number, label)` 對應到 002
  `QuestionSet` 中的 `Blank.cell`，寫回時使用 002 的 `GuidedNotesGateway.write_cells`，不需要轉換格式。
- `to_result_payload()`（`GET /api/buzz/results`）的結構與 004 結果檢視所需一致：每題的題號、題型、搶答成功的
  組別與每個子填空的答案。

## R-28 錯誤碼與 HTTP 狀態（憲章原則 I）

沿用 001 的 `DomainError.of(code, details)`：`message` 與 HTTP 狀態由錯誤碼決定，因情況而異的內容放在 `details`。
新增 11 個錯誤碼（2026-11-29 移除 `QUESTION_ALREADY_TAKEN`，R-37），完整訊息見
[contracts/http-api.md](./contracts/http-api.md)：

| 錯誤碼 | HTTP | 情境 |
|--------|------|------|
| `QUESTIONS_NOT_IMPORTED` | 409 | 開始搶答時尚未匯入題目（AC-008） |
| `BUZZ_ALREADY_STARTED` | 409 | 活動已進行中或已結束時再按開始（AC-009）；`details` 為「目前階段：進行中」或「目前階段：已結束」（FR-001） |
| `ACTIVITY_NOT_IN_PROGRESS` | 409 | 活動不在進行中時按結束 |
| `NOT_IN_GROUP` | 409 | 學生未加入組別或已離開（AC-014） |
| `BUZZ_NOT_STARTED` | 409 | 活動仍在準備中時送出 |
| `BUZZ_ENDED` | 409 | 搶答已結束後送出（AC-006） |
| `QUESTION_NOT_FOUND` | 404 | 題號不存在 |
| `INCOMPLETE_ANSWER` | 422 | 有子填空未填寫或只有空白（AC-004、AC-015） |
| `INVALID_ANSWER` | 422 | 答案超過 200 字，或答案數多於子填空數（AC-015） |
| `ALREADY_SUBMITTED` | 409 | 本組已送出這一題（AC-012、AC-017） |
| `RESULTS_NOT_AVAILABLE` | 409 | 搶答結束前要求結果（AC-005） |

- 002 的 `ACTIVITY_NOT_PREPARING` 訊息是「無法匯入題目」，不適合開始搶答，因此另設 `BUZZ_ALREADY_STARTED`。
- 驗證順序：學生身分（403）→ 請求格式（422 `INVALID_REQUEST`）→ 已加入組別 → 活動階段 → 題號 → 答案內容 →
  本組是否已送出。學生身分在最前，老師 token 送出答案回 403。所有錯誤只涉及本組或活動本身，不會因其他組的作答
  而出現不同的錯誤（FR-011）。

## R-29 前端

**決定**：

- 學生：`GroupWaitingView`（001）依階段切換三個區塊——等待（準備中）、`AnswerSheetView` 作答表（進行中）、
  `BuzzResultView` 搶答結果（已結束且 `results_available`）。作答表每題一列：題號、子填空輸入框（題組為（1）（2）…）、
  狀態（未作答／已送出，2026-11-29 修正）；只有本組已送出的題目停用輸入與送出按鈕，其他組是否作答不影響畫面。
  送出成功後顯示「本組已送出，結果於搶答結束後公布」，不顯示「本組搶答成功」（FR-011）。
- 老師：`BuzzControlPanel` 掛在 `TeacherConsoleView`（001），顯示「開始搶答」（準備中且已匯入題目時可按）、
  「結束搶答」（進行中可按，需 `window.confirm` 確認）、作答總覽表（每題依收到順序列出所有組的作答：組別、
  送出者、答案、時間，第一筆標示「搶答成功」，2026-11-29 修正）與各組作答狀況（每組已送出的題號，並標示其中
  搶答成功的題號；尚未送出者顯示「尚未送出任何題目」，AC-021）。結束後改為只顯示每題搶答成功的作答，即搶答
  結果（FR-016）。
- 顯示邏輯放在 `view_state.js` 的純函式並以 `node --test` 測試：`shouldEndBuzz(confirmFn)`（AC-010：確認框取消時
  不送出結束請求）、`answerSheetRows(progress)`（2026-11-29 起只需本組的作答表）、
  `buzzControlState(activity, questionSet, board)`、`boardRows(board)`、`groupSummaryRows(board)`、`resultRows(result)`，
  以及調整後的 `waitingViewReaction`。
- 套用推播前一律比對 version（R-24）；送出成功後以 HTTP 回應立即更新該題，等推播到達時因 version 不較新而略過。

## R-30 測試命名與圖表驗證

**決定**：

- 測試檔與函式加上 `003` 前綴（`tests/integration/test_003_us2_submit.py`、`test_003_ac_003_...`），沿用 002 R-20。
- `scripts/verify_diagrams.py` 的 `ACTIVE_FEATURES` 在 003 規劃時為 `("001", "002")`；003 的類別圖在程式完成前
  作為參考圖（002 R-20 的規則），Polish 階段（T052）加入 `"003"`，004 完成後為 `("001", "002", "003", "004")`。003 修改 001 的類別（`Activity`、`ActivityService`、
  `ActivityRepository`、`InputValidator`、`EventType`、`ErrorCode`）時，新增的成員必須已記載在 003 類別圖，
  否則「程式 → 類別圖」方向會回報，因此每個 Phase 的關卡都能抓到圖表遺漏。

## R-37 需求修正：學生看不到其他組的作答狀況（2026-11-29）

**背景**：spec Clarifications Session 2026-11-29。原設計讓所有學生共用同一份 `buzz.progress`（含 `taken`、
`winner_group_name`），並以 `QUESTION_ALREADY_TAKEN` 拒絕其他組的送出。學生因此在搶答結束前就知道其他組已作答、
由哪一組搶到，洩漏了其他組的作答狀況，違反核心需求。

**決定**：

1. **保存每一筆有效作答**：`BuzzBoard` 以 `_submissions: dict[int, list[Submission]]` 依伺服器收到的順序保存每題
   的作答，取代 `_winners`。`record` 只拒絕同組重複送出（`ALREADY_SUBMITTED`），其餘一律保存並使 `version + 1`；
   仍為同步、不含 `await`（R-23）。`winner_of(number)` 回傳該題第一筆，新增 `submissions_of(number)` 回傳該題依
   順序排列的所有作答。`results()` 與 `QuestionResult.winner` 的意義不變（每題第一筆），004 的寫回與 CSV 不需修改。
2. **移除錯誤碼 `QUESTION_ALREADY_TAKEN`**：已沒有任何情境會用到；留著不用的錯誤碼會讓錯誤碼契約與文件多一個
   「不會出現」的項目，也可能在日後被誤用而把其他組的狀況送回學生。003 新增的錯誤碼由 12 個減為 11 個；
   `ALREADY_SUBMITTED` 的訊息改為「本組已送出這一題…」。
3. **學生事件依組別推播**：`buzz.progress` 的對象改為 `Audience(activity_id, role=STUDENT, group_id)`（001 的
   `Audience` 已有 `group_id`，不需修改 001），內容由 `to_progress_payload(group_id)` 產生，每題只有 `number`、
   `blank_labels` 與 `submitted`。某組送出後只推播給該組；其他組的學生不會收到任何事件。開始搶答時對每一組各
   推播一次（內容相同，但仍依組別送出，與之後的規則一致）。
4. **學生的 version 改為組別專屬**：`group_version(group_id)` ＝ 1 ＋ 本組有效作答數。若沿用整份總覽的
   `version`，學生從版本號的跳動就能算出其他組送出了幾次（旁路洩漏），因此 `buzz.progress`、`GET /api/buzz/sheet`
   與送出回應都使用組別 version；老師的 `buzz.board` 仍使用 `BuzzBoard.version`。001「只套用較新的 version」規則
   不變。
5. **送出回應不分成敗**：成功一律回 `{question_number, status: "SUBMITTED", version}`，沒有任何可區分是否搶答成功
   的欄位；前端顯示「本組已送出，結果於搶答結束後公布」（FR-011）。原本的 `OWN_GROUP_WON` 不再使用。
6. **老師總覽列出所有作答**：`to_board_payload()` 每題新增 `submissions`（依 `sequence` 排序的所有作答；每筆為
   `to_board_entry()` 加上 `is_winner`），既有的 `taken`、`winner_group_name`、`winner` 保留（`winner` 即
   `submissions` 的第一筆），老師端的既有欄位不需改名。搶答結束後，老師畫面只顯示每題的 `winner`，與學生看到的
   搶答結果相同（FR-016）；`GET /api/teacher/buzz/board` 在結束後仍回傳完整總覽（只給老師，資料依 FR-017 保存），
   但畫面不顯示未搶答成功的作答。
7. **結果只含搶答成功的作答**：`to_result_payload()` 與 `results()` 只使用每題的第一筆（FR-015、AC-031）。

**驗證**：R-23 的併發測試與 R-25 的可見性測試已依上述規則調整；另以單元測試檢查 `group_version` 只在本組送出時
增加、`submissions_of` 的順序與 `sequence` 一致、`winner_of` 不因之後的作答而改變。

**考慮過的替代方案**：

- **所有學生仍收同一份事件，只移除 `taken` 與 `winner_group_name`**：每次有任何一組送出都會推播給所有學生，
  學生從推播的時機就能知道有人作答，仍然洩漏。
- **學生沿用整份總覽的 `version`**：見決定 4，版本號的跳動會透露其他組的作答次數。
- **保留 `QUESTION_ALREADY_TAKEN` 但不再使用**：見決定 2。
