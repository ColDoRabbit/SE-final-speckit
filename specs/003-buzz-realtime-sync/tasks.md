---

description: "子功能 003：搶答流程與即時同步 — 實作任務清單"
---

# Tasks: 子功能 003：搶答流程與即時同步

**Input**: `specs/003-buzz-realtime-sync/` 的設計文件
**Prerequisites**: [plan.md](./plan.md)、[spec.md](./spec.md)、[research.md](./research.md)、
[data-model.md](./data-model.md)、[contracts/http-api.md](./contracts/http-api.md)、
[contracts/websocket.md](./contracts/websocket.md)、[quickstart.md](./quickstart.md)、`diagrams/003-*.puml`

**Tests**: 依憲章原則 III，每個功能都要有正常案例與邊界案例的自動化測試，因此本清單包含測試任務。測試先寫、
先確認失敗，再實作。003 的測試檔名以 `test_003_` 開頭，整合測試函式名稱以 `test_003_ac_###_` 開頭（research R-30）。

**Traceability**: 依憲章原則 VI，每個任務在描述最後以括號標註對應的 FR／AC／SC；純基礎建設任務標註 `Setup`
或其支援的需求。

**Organization**: US1＝老師開始與結束搶答（P1），US2＝學生代表組別作答（P1），US3＝結束前看不到其他組的作答狀況（P1），
US4＝老師即時掌握作答（P2），US5＝階段同步與搶答結果（P2）。

## Format: `[ID] [P?] [Story] Description`

- **[P]**：可平行執行（不同檔案，且不依賴尚未完成的任務）
- **[Story]**：所屬 user story（US1 ~ US5）
- 路徑皆相對於 repo 根目錄

## Phase 關卡（憲章原則 III）

每個 Phase 結束時執行下列**單一**指令，回報**實際執行的指令與結果**（通過／失敗數量、失敗說明）。全部通過才可進入
下一個 Phase；001、002 的全部測試（含 `test_verify_diagrams.py` 與前端 `node --test`）在每個 Phase 都必須維持通過：

```powershell
python -m pytest
```

---

## Phase 1: Setup（錯誤碼、事件型別與測試輔助）

**Purpose**: 所有 user story 共用的錯誤碼、事件型別與測試工具

- [X] T001 [P] 先寫錯誤碼測試，檔案：tests/unit/test_003_error_codes.py（FR-019；憲章原則 I）：比照 002，從
  `specs/003-buzz-realtime-sync/contracts/http-api.md` 的錯誤碼表讀出 12 個新錯誤碼，參數化驗證 `DomainError.of(code)`
  的 HTTP 狀態與 `message` 與契約**逐字相同**；確認 001、002 的既有錯誤碼仍存在。
- [X] T002 擴充錯誤碼，檔案：src/quiz_app/domain/errors.py、tests/unit/test_002_error_codes.py（FR-019；research R-28）：
  `ErrorCode` 新增 `QUESTIONS_NOT_IMPORTED`、`BUZZ_ALREADY_STARTED`、`ACTIVITY_NOT_IN_PROGRESS`、`NOT_IN_GROUP`、
  `BUZZ_NOT_STARTED`、`BUZZ_ENDED`、`QUESTION_NOT_FOUND`、`INCOMPLETE_ANSWER`、`INVALID_ANSWER`、`ALREADY_SUBMITTED`、
  `QUESTION_ALREADY_TAKEN`、`RESULTS_NOT_AVAILABLE`，`_ERROR_SPECS` 加入與契約逐字相同的狀態與訊息；002 的
  `test_total_number_of_codes` 改為「001＋002＋003 的錯誤碼總數」。
- [X] T003 [P] 新增事件型別，檔案：src/quiz_app/realtime/events.py（FR-003、FR-013、FR-014；research R-24）：
  `EventType.BUZZ_PROGRESS = "buzz.progress"`、`EventType.BUZZ_BOARD = "buzz.board"`。
- [X] T004 [P] 建立搶答測試輔助，檔案：tests/support/buzz_helpers.py（Setup；憲章原則 III）。內容如下：
  - `prepare_activity(container, clock, questions=None, groups=("第一組", "第二組", "第三組"))`：建立活動、以 002 的學習單
    產生器與 `GuidedNotesParser` 建立 `QuestionSet` 並存入 `QuestionRepository`（不經 Google、不經匯入 API），回傳活動。
    `questions` 預設為 6 題：`[group(1, 2), group(2, 2), single(3), single(4), single(5), single(6)]`；併發測試傳入 20 題單題，
    `groups` 可傳入 6 組。
  - `join_student(client, container, activity, group_name, nickname)`：建立學生 token 並以 001 的 `/api/join` 加入，回傳 token。
  - `start_buzz(client, teacher_token)`、`submit(client, token, number, answers)`：呼叫 003 的 API。
  - `async_client(app)`：回傳 `httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test")`，供併發測試使用。
  - `find_answer_leaks(data, markers)`：遞迴掃描 dict／list，回傳所有名為 `answers`、`answer`、`text` 的鍵，以及含有任一
    標記字串的值（research R-25）。

**Checkpoint**: 執行 Phase 關卡指令並回報結果。

---

## Phase 2: Foundational（domain、儲存與答案驗證）

**Purpose**: 所有 user story 都需要的資料結構；完成前不得開始任何 user story

### 測試（先寫、確認失敗）

- [X] T005 [P] 撰寫 `Activity` 擴充的單元測試，檔案：tests/unit/test_003_activity_start.py（FR-001、FR-004；data-model）：
  `start(now)` 使 `PREPARING → IN_PROGRESS`、記錄 `started_at`（等於傳入的伺服器時間 `now`）、`version + 1`；`results_available()`
  在「準備中」「進行中」「準備中就結束」為 `False`，在「開始後才結束」為 `True`；`to_state_payload()` 含 `results_available`。
- [X] T006 [P] 撰寫 `BuzzBoard` 單元測試，檔案：tests/unit/test_003_buzz_board.py（FR-008 ~ FR-010、FR-012 ~ FR-015、FR-017；
  data-model）。案例：
  - `question(n)` 找不到時 `QUESTION_NOT_FOUND`；`version` 建立時為 1。
  - `record`：第一筆保存、`version + 1`、`winner_of` 回傳該筆；同組再送 `ALREADY_SUBMITTED`；其他組送 `QUESTION_ALREADY_TAKEN`，
    `details` 含搶到的組別名稱；被拒絕時 `version` 不變；`next_sequence()` 為成功筆數 + 1。
  - `to_progress_payload()` 的鍵**完全等於** `{activity_id, version, questions}`，每題的鍵完全等於
    `{number, blank_labels, taken, winner_group_name}`（白名單，不含答案、題型、組別 id、暱稱、session；research R-25）。
  - `to_board_payload()` 的鍵完全等於 `{activity_id, version, groups, questions}`；`groups` 為所有組別的
    `{group_id, name}`（依建立順序，含尚未搶到題目的組別）；每題的鍵完全等於
    `{number, kind, blank_labels, taken, winner_group_name, winner}`；`winner` 為 `to_board_entry()`（組別、暱稱、答案、
    `received_at`、`sequence`）或 `None`，不含 `session_token`。
  - `results()` 依題目順序、未被搶答者 `winner is None`；`to_result_payload()` 符合 contracts 的 `BuzzResultView`。
- [X] T007 [P] 撰寫答案驗證單元測試，檔案：tests/unit/test_003_validate_answers.py（FR-007；AC-004、AC-015；data-model 驗證規則）：
  單題與題組的正常案例（回傳去除前後空白的 `BlankAnswer`，label 對應 `blank_labels`）；「答案數少於子填空數，或某個答案去除
  空白後為空」→ `INCOMPLETE_ANSWER`，每個未填寫的子填空一筆 `details`（「（2）尚未填寫」；單題為「請輸入答案」）；「答案數多於
  子填空數」→ `INVALID_ANSWER`（「這一題只有 N 個填空」）；「某個答案去除空白後超過 200 字」→ `INVALID_ANSWER`（「（1）超過
  200 字」）；剛好 200 字可通過。
- [X] T008 [P] 撰寫儲存單元測試，檔案：tests/unit/test_003_repositories.py（FR-016、FR-018）：`BuzzRepository.save`／
  `find_by_activity`（不同活動互不影響、未開始者為 `None`）；`ActivityRepository.find_latest_activity()` 回傳最後建立的活動
  （含已結束者），沒有活動時為 `None`。

### 實作

- [X] T009 擴充 `Activity`，檔案：src/quiz_app/domain/models.py（FR-001、FR-004；research R-26）：新增欄位
  `started_at: datetime | None = None`、`start(now: datetime) -> None`、`results_available() -> bool`，`to_state_payload()`
  加入 `"results_available"`。
- [X] T010 同步 001 的狀態欄位，檔案：src/quiz_app/api/schemas.py、src/quiz_app/api/activity_controller.py、
  tests/contract/test_us1_contract.py、tests/contract/test_us2_contract.py、tests/unit/test_models.py（FR-004；contracts「001
  端點的調整」）：`ActivityStateView` 新增 `results_available: bool`，`activity_state_view()` 與 `to_activity_view()` 填入；
  001 測試中比對活動欄位集合的斷言加入 `results_available`（其餘斷言不變）。
- [X] T011 [P] 實作 domain，檔案：src/quiz_app/domain/buzz.py（FR-007 ~ FR-010、FR-012 ~ FR-017；data-model）：`BuzzQuestion`、
  `BuzzGroup`、`BlankAnswer`、`Submission`（含 `to_board_entry()`，不輸出 `session_token`）、`QuestionResult`（`to_payload()`）、
  `BuzzBoard`（`question`、`record`、`winner_of`、`next_sequence`、`results`、三個 payload 方法；`record` 為同步方法、不含 `await`；
  payload 以白名單欄位組成）。不得 import 網路或 Google 套件。
- [X] T012 [P] 實作儲存，檔案：src/quiz_app/repositories/buzz_repository.py、src/quiz_app/repositories/activity_repository.py
  （FR-016、FR-018）：`BuzzRepository`（`save`、`find_by_activity`）；`ActivityRepository.find_latest_activity()`。
- [X] T013 [P] 實作答案驗證，檔案：src/quiz_app/services/input_validator.py（FR-007）：`MAX_ANSWER_LENGTH = 200`、
  `validate_answers(question: BuzzQuestion, answers: list[str]) -> list[BlankAnswer]`，依 data-model 的驗證規則拋出
  `INCOMPLETE_ANSWER`／`INVALID_ANSWER`（所有問題一起列在 `details`）。
- [X] T014 組裝儲存，檔案：src/quiz_app/main.py（Setup）：`AppContainer` 新增 `buzz_repository: BuzzRepository`。

**Checkpoint**: 執行 Phase 關卡指令並回報結果。

---

## Phase 3: User Story 1 — 老師開始與結束搶答（Priority: P1）🎯 MVP 第一步

**Goal**: 老師在已匯入題目的準備中活動開始搶答、在進行中結束搶答；所有畫面收到階段變化。

**Independent Test**: 以 API 開始與結束搶答，活動狀態依序變為 IN_PROGRESS、ENDED，學生 WebSocket 收到
`activity.state_changed`；沒有題目、階段不符、學生身分都被拒絕且狀態不變。

### 測試（先寫、確認失敗）

- [X] T015 [P] [US1] 撰寫 `ActivityService` 開始與結束的單元測試，檔案：tests/unit/test_003_activity_service.py（FR-001 ~ FR-003；
  AC-008、AC-009）：檢查順序（沒有活動 `NO_CURRENT_ACTIVITY` → 不在準備中 `BUZZ_ALREADY_STARTED`，`details` 為
  「目前階段：進行中」或「目前階段：已結束」 → 沒有題目
  `QUESTIONS_NOT_IMPORTED`），被拒絕時活動與 version 不變；成功時以題目清單建立 `BuzzBoard`（`blank_labels` 來自 002
  `Blank.label`、組別依建立順序）並存入 `BuzzRepository`；以假的 publisher 驗證發布 `activity.state_changed`
  （`Audience(activity_id)`）、`buzz.progress`（`Audience(activity_id, STUDENT)`）、`buzz.board`（`Audience(role=TEACHER)`）；
  `end_buzz` 只在進行中允許（`ACTIVITY_NOT_IN_PROGRESS`），成功後 `results_available` 為 `True`。
- [X] T016 [P] [US1] 撰寫 US1 整合測試，檔案：tests/integration/test_003_us1_phase.py（FR-001 ~ FR-003；AC-001、AC-006、AC-008、
  AC-009、AC-011）：
  - AC-001：學生 WebSocket 在開始後收到 `activity.state_changed`（IN_PROGRESS）與 `buzz.progress`（含所有題號）。
  - AC-006：結束後學生 WebSocket 收到 ENDED 且 `results_available: true`（「無法再送出」由 T025 驗證）。
  - AC-008：沒有匯入題目 → 409 `QUESTIONS_NOT_IMPORTED`，活動仍為準備中。
  - AC-009：進行中再開始、結束後再開始 → 409 `BUZZ_ALREADY_STARTED`，`details` 分別為「目前階段：進行中」「目前階段：已結束」
    （FR-001：說明目前的階段）；準備中結束 → 409 `ACTIVITY_NOT_IN_PROGRESS`。
  - AC-011：學生 token 呼叫開始與結束 → 403，沒有 token → 401，活動不變。
- [X] T017 [P] [US1] 撰寫契約測試，檔案：tests/contract/test_003_buzz_contract.py（contracts/http-api.md）：開始與結束的回應為
  `{activity: ActivityStateView}`（鍵含 `results_available`）；各錯誤回應符合 `{error: {code, message, details}}`。
  另建立參數化測試 `test_003_unauthorized_requests_rejected`（憲章原則 IV：每個受保護的端點都要有拒絕未授權請求的測試），
  以 `PROTECTED_ENDPOINTS` 清單列出（方法、路徑、需要的角色、合法 body）；本任務先列入 `POST /api/teacher/buzz/start` 與
  `POST /api/teacher/buzz/end`，其餘端點由 T027、T036、T044 在建立時加入。每個端點測兩種情況：沒帶 token → 401
  `UNAUTHENTICATED`；用錯角色的 token（老師端點用學生 token、學生端點用老師 token）→ 403 `FORBIDDEN`。兩種情況都在
  搶答進行中且已有組別搶答成功時送出：以 API 開始搶答後，因送出答案的端點要到 T030 才建立，直接以
  `container.buzz_repository.find_by_activity(activity_id).record(Submission(…))` 寫入一筆含標記字串的作答（後續 Phase
  也沿用同一做法）。回應經 `find_answer_leaks(…, markers)` 掃描為空；請求前後活動的 `status` 與 `version`、作答總覽的
  `version` 與作答筆數都不變。
- [X] T018 [P] [US1] 撰寫 `buzzControlState` 的 Node 測試，檔案：tests/frontend/view_state.test.mjs（FR-001、FR-002；research R-29）：
  準備中且已匯入題目 → 可開始；準備中未匯入 → 不可開始並提示「請先匯入題目」；進行中 → 可結束、不可開始；已結束或沒有活動 →
  兩者都不可按。另測 `shouldEndBuzz(confirmFn)`（AC-010）：`confirmFn` 回傳 `false` 時為 `false`（不送出結束請求），回傳
  `true` 時為 `true`，且確認訊息為「結束後學生無法再送出答案，確定要結束搶答嗎？」。

### 實作

- [X] T019 [US1] 實作 `start_buzz`／`end_buzz`，檔案：src/quiz_app/services/activity_service.py、src/quiz_app/main.py
  （FR-001 ~ FR-003；research R-26）：建構參數新增 `QuestionRepository`、`BuzzRepository`；依 T015 的檢查順序；開始時
  `activity.start(clock.now())`、建立並保存 `BuzzBoard`，發布三個事件；結束時 `activity.end()` 並發布
  `activity.state_changed`。同步方法、不含 `await`。
- [X] T020 [US1] 老師端點，檔案：src/quiz_app/api/buzz_controller.py、src/quiz_app/api/schemas.py、src/quiz_app/main.py（FR-001、
  FR-002；contracts）：`APIRouter`；`POST /api/teacher/buzz/start`、`POST /api/teacher/buzz/end`（`teacher_session` 相依，
  `async def`），回傳 `{activity: ActivityStateView}`；在 `create_app` 掛載 router。
- [X] T021 [P] [US1] 實作 `buzzControlState(activity, questionSet, board)` 與 `shouldEndBuzz(confirmFn)`（以固定的確認訊息呼叫
  `confirmFn`，回傳是否送出結束請求），檔案：src/quiz_app/static/js/view_state.js（R-29；AC-010）。
- [X] T022 [US1] 老師的開始與結束介面，檔案：src/quiz_app/static/js/buzz_control_panel.js、src/quiz_app/static/teacher.html、
  src/quiz_app/static/css/app.css、src/quiz_app/static/js/teacher_console_view.js（FR-001、FR-002；AC-010）：
  `mountBuzzControlPanel(root, api)`；「開始搶答」「結束搶答」依 `buzzControlState` 啟用；按下結束時以
  `shouldEndBuzz(window.confirm)` 決定是否送出請求，取消時不送出（AC-010）；失敗時以 `showError` 顯示；
  `activity.state_changed` 時更新面板，準備中時題目匯入面板照常顯示。

**Checkpoint**: 執行 Phase 關卡指令並回報結果；手動執行 quickstart 情境 1、2、10、11。

---

## Phase 4: User Story 2 — 學生代表組別作答（Priority: P1）

**Goal**: 學生取得作答表、送出答案；伺服器依收到順序判定每題的搶答成功組別，同步通知所有人。

**Independent Test**: 開始搶答後學生送出答案得到 `OWN_GROUP_WON`；其他組再送同一題被拒；併發送出時每題恰好一組成功。

### 測試（先寫、確認失敗）

- [X] T023 [P] [US2] 撰寫 `BuzzService` 送出與作答表的單元測試，檔案：tests/unit/test_003_buzz_service.py（FR-005 ~ FR-011、FR-013；
  AC-014）：未加入或已離開 → `NOT_IN_GROUP`；準備中 → `BUZZ_NOT_STARTED`；已結束 → `BUZZ_ENDED`；題號不存在 →
  `QUESTION_NOT_FOUND`；驗證錯誤原樣傳出；任何錯誤都不產生作答紀錄、不發布事件；成功時 `received_at == clock.now()`、
  `sequence` 遞增、`group_name` 與 `nickname` 正確，發布 `buzz.progress`（學生）與 `buzz.board`（老師）各一次；`get_sheet`
  回傳 `own_group_name`、`status` 與 progress 內容，不含答案。
- [X] T024 [P] [US2] 撰寫不可分割性測試，檔案：tests/unit/test_003_atomicity.py（FR-008；research R-23）：
  `inspect.iscoroutinefunction` 對 `BuzzService.submit`、`BuzzBoard.record`、`InputValidator.validate_answers` 皆為 `False`；
  `buzz_controller` 的送出端點為 coroutine（`async def`，避免被丟到執行緒池）。
- [X] T025 [P] [US2] 撰寫 US2 整合測試，檔案：tests/integration/test_003_us2_submit.py（FR-005 ~ FR-013；AC-002、AC-004、AC-006、
  AC-013 ~ AC-017、AC-028、AC-029）：
  - AC-002：第一組、第二組先後送出第 1 題 → 第一組 200 `OWN_GROUP_WON`、第二組 409 `QUESTION_ALREADY_TAKEN`。
  - AC-004：題組只填一個子填空 → 422 `INCOMPLETE_ANSWER`，`details` 指出（2）。
  - AC-006：結束搶答後送出 → 409 `BUZZ_ENDED`，沒有作答紀錄。
  - AC-013：同組另一名學生的 WebSocket 收到 `buzz.progress`，第 3 題的 `winner_group_name` 為本組名稱。
  - AC-014：未加入、已離開的學生送出 → 409 `NOT_IN_GROUP`。
  - AC-015：只有空白 → 422 `INCOMPLETE_ANSWER`；201 字 → 422 `INVALID_ANSWER`；該題仍未被搶答。
  - AC-016：`GET /api/buzz/sheet` 每題只有題號、子填空編號、是否已被搶答與搶到的組別名稱，不含學習單產生器填入的任何
    題目敘述。
  - AC-017：本組已搶到再送 → 409 `ALREADY_SUBMITTED`，原答案不變（以老師總覽驗證）。
  - AC-028：先送第 6 題再送第 2 題，兩題都成功。
  - AC-029：第二組送出第 1 題被拒，`details` 含「第一組」；第二組學生的 `buzz.progress` 中第 1 題為 `taken` 且
    `winner_group_name == "第一組"`。
  - 老師 token 送出 → 403；`answers` 不是字串陣列 → 422 `INVALID_REQUEST`。
- [X] T026 [P] [US2] 撰寫併發測試，檔案：tests/integration/test_003_concurrency.py（FR-008、FR-009；AC-003、AC-012；SC-002；
  research R-23）：使用 `async_client` 與 `asyncio.gather`（以 `asyncio.run` 執行）：
  - 6 組各一名學生，20 題，每一輪讓 6 組**同時**送出第 r 題，共 20 輪：每輪恰好一個 200、其餘 5 個為 409
    `QUESTION_ALREADY_TAKEN`；`GET /api/teacher/buzz/board`（Phase 6 前以 `container.buzz_repository` 驗證）與
    `GET /api/buzz/sheet` 的搶答成功組別都等於回 200 的那一組（AC-003、SC-002）。
  - 同一組 3 名學生同時送出同一題：恰好一個 200、其餘為 409 `ALREADY_SUBMITTED`，該題只有一筆作答（AC-012）。
- [X] T027 [US2] 補充契約測試，檔案：tests/contract/test_003_buzz_contract.py：`POST /api/buzz/answers` 成功回應的鍵**完全等於**
  `{question_number, status, version}`；`GET /api/buzz/sheet` 符合 `BuzzProgressView`（每題的鍵完全等於 `{number, blank_labels, taken, winner_group_name}`，另含
  `own_group_name`、`status`）；
  檢查順序：老師 token 且 body 錯誤時回 403、活動準備中且題號不存在時回 `BUZZ_NOT_STARTED`。
  `PROTECTED_ENDPOINTS`（T017）加入 `GET /api/buzz/sheet` 與 `POST /api/buzz/answers`（學生角色）。
- [X] T028 [US2] 撰寫 `answerSheetRows` 的 Node 測試，檔案：tests/frontend/view_state.test.mjs（FR-013；research R-29）：
  每題的狀態為「尚可作答」「本組搶答成功」或「已被第二組搶答」（比對 `winner_group_name` 與本組名稱）；已被搶答者不可送出；
  題組輸入欄位為（1）（2）…、單題一個欄位；輸入資料中不含任何答案欄位。

### 實作

- [X] T029 [US2] 實作 `BuzzService` 的送出與作答表，檔案：src/quiz_app/services/buzz_service.py（FR-005 ~ FR-011、FR-013；
  research R-23）：建構參數為 `MembershipService`、`ActivityRepository`、`BuzzRepository`、`InputValidator`、`Clock`、
  `EventPublisher`；`submit(session, question_number, answers)` 依 contracts 的檢查順序，**從讀取到 `record` 之間不得有
  `await`**；成功後發布 `buzz.progress`、`buzz.board`；`get_sheet(session)`；私有 `_require_member(session)`。
- [X] T030 [US2] 學生端點，檔案：src/quiz_app/api/buzz_controller.py、src/quiz_app/api/schemas.py、src/quiz_app/main.py（FR-005、
  FR-011；contracts）：`SubmitAnswerRequest(question_number: int, answers: list[str])`（不含任何時間欄位）；`GET /api/buzz/sheet`、
  `POST /api/buzz/answers`（`student_session` 相依、`async def`、直接呼叫同步的 `submit`）；成功回應只含
  `{question_number, status: "OWN_GROUP_WON", version}`；`AppContainer` 新增 `buzz_service`。
- [X] T031 [P] [US2] 實作 `answerSheetRows(progress, ownGroupName)`，檔案：src/quiz_app/static/js/view_state.js（R-29）。
- [X] T032 [US2] 學生作答表，檔案：src/quiz_app/static/js/answer_sheet_view.js、src/quiz_app/static/student.html、
  src/quiz_app/static/css/app.css、src/quiz_app/static/js/group_waiting_view.js（FR-006、FR-011 ~ FR-013；AC-001、AC-016）：
  `mountAnswerSheetView(root, api)`；進行中時 `GroupWaitingView` 切換為作答表並 `GET /api/buzz/sheet`；每題一列（題號、子填空
  輸入框、狀態、送出按鈕），已被搶答者停用；送出期間停用按鈕；成功後以回應的 `version` 更新該題；錯誤以 `showError` 顯示；
  處理 `buzz.progress` 推播時以 `activity_id` 比對 version，只套用較新的內容（research R-24）。

**Checkpoint**: 執行 Phase 關卡指令並回報結果；手動執行 quickstart 情境 3 ~ 8。

---

## Phase 5: User Story 3 — 搶答結束前看不到其他組的作答狀況（Priority: P1）

**Goal**: 學生端的任何回應與推播在搶答結束前都不含答案；學生拿不到老師總覽與結果。

**Independent Test**: 以標記字串送出答案後，掃描學生收到的所有推播與 API 回應，沒有任何答案欄位或標記字串。

- [X] T033 [P] [US3] 撰寫可見性整合測試，檔案：tests/integration/test_003_us3_visibility.py（FR-012 ~ FR-015；AC-005、AC-018、
  AC-019；SC-003；research R-25）：各組以含唯一標記的答案（例如「ANSWER-MARKER-第二組」）送出後：
  - AC-018：第一組學生 WebSocket 收到的所有訊息經 `find_answer_leaks` 掃描為空（包含第二組搶到的題目）。
  - 學生的 `GET /api/buzz/sheet`、送出成功與失敗的回應、`GET /api/sessions/me`、錯誤回應都沒有答案欄位或標記字串
    （包括本組自己的答案）。
  - AC-005：學生的 API 都不接受組別參數；請求加上其他組的 `group_id`／`group_name` 參數時，回應內容與不加時完全相同
    （結果 API 在搶答中回 409 的部分由 T042 驗證，因為結果端點於 Phase 7 才建立）。
  - AC-019：學生 `GET /api/teacher/buzz/board` → 403，回應沒有答案。
  - 對照組：同一份作答總覽的 `BuzzBoard.to_result_payload()` 含標記字串，證明掃描方法有效（不依賴 Phase 7 的結果端點）。
- [X] T034 [US3] 依 T033 的結果修正任何洩漏（若有），檔案：src/quiz_app/domain/buzz.py、src/quiz_app/services/buzz_service.py
  （FR-012）。

**Checkpoint**: 執行 Phase 關卡指令並回報結果；手動執行 quickstart 情境 9。

---

## Phase 6: User Story 4 — 老師即時掌握作答狀況（Priority: P2）

**Goal**: 老師畫面即時顯示每題搶到的組別、送出者與答案；重新整理後仍在。

**Independent Test**: 學生送出後老師 WebSocket 收到 `buzz.board`；`GET /api/teacher/buzz/board` 回傳同一份總覽。

### 測試（先寫、確認失敗）

- [X] T035 [P] [US4] 撰寫 US4 整合測試，檔案：tests/integration/test_003_us4_board.py（FR-014；AC-020、AC-021）：AC-020：學生送出後
  老師 WebSocket 收到 `buzz.board`，該題有組別、暱稱、答案、`received_at`、`sequence`，不含 `session_token`；AC-021：
  `GET /api/teacher/buzz/board` 與最新推播內容相同，且 `groups` 列出所有組別（含尚未搶到題目的第三組）；最近一場活動
  尚未開始時為 `{"board": null}`。
- [X] T036 [US4] 補充契約測試，檔案：tests/contract/test_003_buzz_contract.py：`GET /api/teacher/buzz/board` 符合契約範例的欄位
  （含 `board.activity.results_available`）。`PROTECTED_ENDPOINTS`（T017）加入 `GET /api/teacher/buzz/board`（老師角色）。
- [X] T037 [US4] 撰寫 `boardRows` 的 Node 測試，檔案：tests/frontend/view_state.test.mjs（FR-014）：每題的題號、搶到的組別、送出者、
  答案（題組以「（1）葉綠體；（2）二氧化碳」呈現）與時間；未被搶答者顯示「尚未被搶答」。另測 `groupSummaryRows(board)`
  （AC-021）：依 `groups` 順序每組一列，列出該組搶到的題號（依題號排序）；沒有搶到任何題目的組別顯示「尚未搶到題目」。

### 實作

- [X] T038 [US4] 實作 `get_board`，檔案：src/quiz_app/services/buzz_service.py（FR-014、FR-016）：檢查老師角色；以
  `ActivityRepository.find_latest_activity()` 找最近一場活動，回傳其 `BuzzBoard.to_board_payload()` 與活動狀態，沒有時為 `None`。
- [X] T039 [US4] 老師總覽端點，檔案：src/quiz_app/api/buzz_controller.py、src/quiz_app/api/schemas.py（FR-014）：
  `GET /api/teacher/buzz/board`。
- [X] T040 [P] [US4] 實作 `boardRows(board)` 與 `groupSummaryRows(board)`，檔案：src/quiz_app/static/js/view_state.js（FR-014；AC-021）。
- [X] T041 [US4] 老師總覽表，檔案：src/quiz_app/static/js/buzz_control_panel.js、src/quiz_app/static/teacher.html、
  src/quiz_app/static/css/app.css（FR-014；AC-020、AC-021）：載入時 `GET /api/teacher/buzz/board`；處理 `buzz.board` 推播並比對
  version；作答總覽表依 `boardRows` 呈現，各組作答狀況依 `groupSummaryRows` 呈現。

**Checkpoint**: 執行 Phase 關卡指令並回報結果；手動執行 quickstart 情境 4。

---

## Phase 7: User Story 5 — 活動階段即時同步與搶答結果（Priority: P2）

**Goal**: 重新整理或重新連線後畫面正確；搶答結束後學生與老師看到結果；準備中就結束的活動維持 001 行為。

**Independent Test**: 重新連線時收到正確快照；結束後 `GET /api/buzz/results` 回傳每題搶到的組別與答案；老師在建立新活動前都看得到結果。

### 測試（先寫、確認失敗）

- [X] T042 [P] [US5] 撰寫 US5 整合測試，檔案：tests/integration/test_003_us5_sync_results.py（FR-003、FR-004、FR-012、FR-015、
  FR-016、FR-018；AC-005、AC-007、AC-022 ~ AC-027）：
  - AC-005（承接 T033）：搶答進行中學生 `GET /api/buzz/results` → 409 `RESULTS_NOT_AVAILABLE`，回應經 `find_answer_leaks`
    掃描為空；搶答結束後同一請求為 200 且含 T033 使用的標記字串（以 HTTP 驗證對照組）。
  - AC-007：結束後學生 `GET /api/buzz/results` 為 200，每題有搶到的組別與答案，未被搶答者 `winner_group_name` 與 `answers` 為 `null`。
  - AC-022：進行中重新連線，學生依序收到 `activity.state_changed` 與 `buzz.progress`，老師收到 `buzz.board`；`GET /api/buzz/sheet` 一致。
  - AC-023：進行中才加入的學生 `GET /api/buzz/sheet` 看到目前各題狀態。
  - AC-024：結束後老師 `GET /api/teacher/activity` 為 `null`，但 `GET /api/teacher/buzz/board` 回傳已結束活動的結果；建立新活動
    後回傳 `{"board": null}`。
  - AC-025：準備中就建立新活動使其結束 → 學生收到 ENDED 且 `results_available: false`；`GET /api/buzz/results` 為 409
    `RESULTS_NOT_AVAILABLE`。
  - AC-026：進行中建立新活動 → 舊活動學生收到 ENDED 且 `results_available: true`，結果可查。
  - AC-027：新活動開始搶答後所有題目都未被搶答，舊活動的作答不出現。
- [X] T043 [US5] 補充 Node 測試，檔案：tests/frontend/view_state.test.mjs（FR-004、FR-015）：`waitingViewReaction` 在 ENDED 且
  `results_available: true` 時回傳 `"show_results"`，`false` 或缺少時維持 001 的 `"show_ended_and_return"`（001 既有案例不變）；
  `resultRows(result)` 的呈現。
- [X] T044 [US5] 補充契約測試，檔案：tests/contract/test_003_buzz_contract.py：`GET /api/buzz/results` 符合 `BuzzResultView`；
  `buzz.progress`、`buzz.board` 推播的欄位符合 contracts/websocket.md。`PROTECTED_ENDPOINTS`（T017）加入
  `GET /api/buzz/results`（學生角色），此時清單涵蓋 contracts/http-api.md 的全部 6 個端點，並加一個斷言確認清單與
  `app.routes` 中 `/api/teacher/buzz/` 與 `/api/buzz/` 開頭的路由完全一致（新增端點卻漏列時測試失敗）。

### 實作

- [X] T045 [US5] 實作 `get_results` 與連線快照，檔案：src/quiz_app/services/buzz_service.py、src/quiz_app/main.py（FR-003、FR-015；
  research R-24、R-27）：`get_results(session)`（學生所屬活動已結束且 `results_available` 才回傳 `to_result_payload()`，否則
  `RESULTS_NOT_AVAILABLE`；未加入 `NOT_IN_GROUP`）；`progress_events(session)`：學生所屬活動進行中或已結束時回傳 `buzz.progress`、
  老師且最近一場活動有作答總覽時回傳 `buzz.board`；在 `main.py` 以 `gateway.add_snapshot_provider` 註冊（排在 001 的快照之後）。
- [X] T046 [US5] 結果端點，檔案：src/quiz_app/api/buzz_controller.py、src/quiz_app/api/schemas.py（FR-015）：`GET /api/buzz/results`。
- [X] T047 [P] [US5] 實作 `waitingViewReaction` 的 `"show_results"` 與 `resultRows(result)`，檔案：src/quiz_app/static/js/view_state.js。
- [X] T048 [US5] 學生結果畫面與老師結束後的結果，檔案：src/quiz_app/static/js/buzz_result_view.js、src/quiz_app/static/student.html、
  src/quiz_app/static/js/group_waiting_view.js、src/quiz_app/static/js/buzz_control_panel.js、src/quiz_app/static/js/teacher_console_view.js
  （FR-004、FR-015、FR-016；AC-007、AC-024 ~ AC-026）：`mountBuzzResultView(root, api)`；學生收到 ENDED 時依
  `waitingViewReaction` 切換為結果畫面並 `GET /api/buzz/results`，提供「離開」回到加入畫面；重新整理時依 `/api/sessions/me` 的
  `results_available` 還原；老師畫面沒有目前活動時，若 `GET /api/teacher/buzz/board` 有已結束的結果就顯示，直到建立新活動。

**Checkpoint**: 執行 Phase 關卡指令並回報結果；手動執行 quickstart 情境 7、11 ~ 13。

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: 成功標準、品質檢查、圖表一致性與文件

- [X] T049 [P] 撰寫 SC-001／SC-004 測試，檔案：tests/integration/test_003_sc_001_sync_scale.py（SC-001、SC-004）：40 名學生分 6 組
  各自建立 WebSocket 連線，開始與結束搶答時 100% 收到對應的 `activity.state_changed`；送出答案的 HTTP 往返 < 2 秒，推播在 5 秒內
  到達老師與同組學生。
- [X] T050 [P] 撰寫 SC-005 測試，檔案：tests/integration/test_003_sc_005_rejections.py（SC-005；FR-019）：參數化「未開始、已結束、
  未加入組別、沒有這一題、子填空未填寫、只有空白、超過 200 字、本組已搶答成功、已被其他組搶答」，每種都回傳說明原因的訊息，且
  作答總覽的 `version` 與作答筆數不變。
- [X] T051 執行 `ruff check .`、`ruff format --check .`、`mypy` 並修正所有問題（憲章原則 VII）。
- [X] T052 啟用 003 的圖表驗證，檔案：scripts/verify_diagrams.py、tests/unit/test_verify_diagrams.py（憲章原則 VIII；research R-30）：
  `ACTIVE_FEATURES` 改為 `("001", "002", "003")` 並更新對應的單元測試；執行 `python scripts/verify_diagrams.py`，依差異修正程式或
  更新 `.puml`（以 `java -jar plantuml.jar -charset UTF-8 "./diagrams/*.puml"` 重新產生 PNG，寬高 ≤ 4096 px），直到輸出
  「圖表與程式一致」。時序圖的呼叫順序由 US1 ~ US5 的整合測試涵蓋。
- [X] T053 更新 README，檔案：README.md：子功能 003 的功能摘要、老師與學生的操作方式、規格連結。
- [X] T054 依 quickstart 執行手動驗證，結果記錄於 specs/003-buzz-realtime-sync/checklists/quickstart-validation.md（SC-001 ~ SC-005；
  AC-010）：情境 1 ~ 13 逐項記錄；可用 002 的假 gateway 預覽伺服器提供題目；無法手動精準重現的 AC-003、AC-012 註明由
  `test_003_concurrency.py` 涵蓋。
- [X] T055 最終回報：執行 `python -m pytest`，在 specs/003-buzz-realtime-sync/checklists/test-report.md 記錄指令、通過／失敗數量、
  AC 與測試函式的對應表（每條 AC 至少一個測試；AC-010 由 `shouldEndBuzz` 的 Node 測試與手動驗證涵蓋）（憲章原則 III、VI）。

**Checkpoint**: 執行 Phase 關卡指令並回報結果。

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup（Phase 1）**：無相依。T001 → T002。
- **Foundational（Phase 2）**：依賴 Setup，**阻擋所有 user story**。T009 → T010；T011 完成後才能進行 T013。
- **US1（Phase 3）**：依賴 Foundational。
- **US2（Phase 4）**：依賴 US1（需要能開始搶答）。
- **US3（Phase 5）**：依賴 US2（需要能送出答案）。T033 不使用 Phase 7 才建立的結果端點：對照組以
  `BuzzBoard.to_result_payload()` 驗證，結果端點在搶答中回 409 的部分由 T042 驗證。
- **US4（Phase 6）**：依賴 US2。
- **US5（Phase 7）**：依賴 US1、US2；老師結束後看結果依賴 US4 的總覽端點。
- **Polish（Phase 8）**：依賴所有 user story；T052 必須在全部程式完成後執行。

### User Story Dependencies

```text
Setup ─▶ Foundational ─▶ US1 ─▶ US2 ─▶ US3
                                   ├──▶ US4 ─┐
                                   └─────────┴─▶ US5 ─▶ Polish
```

### Within Each Phase

- 測試先寫並確認失敗，再實作。
- 順序：domain → 儲存 → 服務 → 端點 → `main.py` 組裝 → 前端。
- 同一檔案的任務依編號循序進行：
  - `src/quiz_app/main.py`：T014 → T019 → T020 → T030 → T045
  - `src/quiz_app/api/buzz_controller.py`：T020 → T030 → T039 → T046
  - `src/quiz_app/api/schemas.py`：T010 → T020 → T030 → T039 → T046
  - `src/quiz_app/services/buzz_service.py`：T029 → T034 → T038 → T045
  - `src/quiz_app/static/js/view_state.js`：T021 → T031 → T040 → T047
  - `src/quiz_app/static/js/buzz_control_panel.js`：T022 → T041 → T048
  - `src/quiz_app/static/js/group_waiting_view.js`：T032 → T048
  - `tests/frontend/view_state.test.mjs`：T018 → T028 → T037 → T043
  - `tests/contract/test_003_buzz_contract.py`：T017 → T027 → T036 → T044

### Parallel Opportunities

- **Setup**：T001、T003、T004 可平行。
- **Foundational**：測試 T005 ~ T008 平行；實作 T011、T012 平行（T013 依賴 T011 的 `BuzzQuestion`）。
- **US1**：測試 T015 ~ T018 平行；T021 可與後端平行。
- **US2**：T023 ~ T026 平行；T031 可與 T029、T030 平行。
- **US4**：T035 可與 T040 平行。
- **US5**：T042 可與 T047 平行。
- **Polish**：T049、T050 平行。

---

## Parallel Example: User Story 2

```text
Task: "T023 撰寫 BuzzService 送出與作答表的單元測試，檔案：tests/unit/test_003_buzz_service.py"
Task: "T024 撰寫不可分割性測試，檔案：tests/unit/test_003_atomicity.py"
Task: "T025 撰寫 US2 整合測試，檔案：tests/integration/test_003_us2_submit.py"
Task: "T026 撰寫併發測試，檔案：tests/integration/test_003_concurrency.py"
```

## Parallel Example: Foundational

```text
Task: "T005 撰寫 Activity 擴充的單元測試，檔案：tests/unit/test_003_activity_start.py"
Task: "T006 撰寫 BuzzBoard 單元測試，檔案：tests/unit/test_003_buzz_board.py"
Task: "T007 撰寫答案驗證單元測試，檔案：tests/unit/test_003_validate_answers.py"
Task: "T008 撰寫儲存單元測試，檔案：tests/unit/test_003_repositories.py"
```

---

## Implementation Strategy

### MVP First（US1＋US2）

1. 完成 Phase 1 Setup 與 Phase 2 Foundational。
2. 完成 US1（開始與結束）與 US2（送出與判定）：老師能開始、學生能搶答、老師能結束，判定公平且通過併發測試。
3. **停下來驗證**：通過 Phase 關卡；手動執行 quickstart 情境 1 ~ 8、10、11。

### Incremental Delivery

1. Setup＋Foundational：錯誤碼、事件、domain、儲存、驗證。
2. US1：階段轉換（可展示「開始／結束」與學生畫面切換的推播）。
3. US2：搶答（MVP 完成）。
4. US3：可見性把關的完整測試。
5. US4：老師即時總覽。
6. US5：重新連線、結果畫面、001 等待畫面的調整。
7. Polish：成功標準、圖表一致性（001＋002＋003）、文件與最終回報。

每一步都必須通過 Phase 關卡，且不得破壞 001、002 的測試。

---

## Notes

- [P]：不同檔案且不依賴尚未完成的任務。
- 每個任務都標註 FR／AC／SC，以便追溯（憲章原則 VI）。
- 判定路徑（`BuzzService.submit` → `BuzzBoard.record`）不得加入 `await`；T024 會偵測（research R-23）。
- 學生端的任何資料在搶答結束前都不得含答案，也不得含其他組的作答狀況；新增學生可見的欄位時，必須同時更新
  T033 的掃描測試、T056 的 `find_status_leaks` 與 T062 的可見性測試（research R-25、R-37）。
- 若實作時發現圖表需要調整，必須同步更新 `.puml` 並以 `java -jar plantuml.jar -charset UTF-8 "./diagrams/*.puml"`
  重新產生 PNG（憲章原則 VIII）。

---

## Phase 9: 2026-11-29 需求修正（學生看不到其他組的作答狀況）

**取代的既有任務**：T025～T033、T050（原任務的文字與勾選保留為歷史紀錄，行為以本 Phase 為準）。

**來源**：spec Clarifications Session 2026-11-29；research R-37；plan「2026-11-29 需求修正」；contracts 與
data-model 的 2026-11-29 修正；`diagrams/003-*.puml`（已更新並重新產生 PNG）。

**Goal**: 搶答進行中，學生不能透過任何畫面、回應或推播得知其他組是否作答、某題是否已被搶答或由哪一組搶到；
已被搶答的題目仍可送出，每組每題一次；伺服器保存每一筆有效作答與收到的順序，每題第一筆為搶答成功；老師總覽
依收到順序列出所有作答；搶答結果與 004 的寫回、CSV 只用搶答成功的作答。

**Independent Test**: 第二組送出第 1 題後，第一組學生沒有收到任何事件、作答表（含 `version`）完全不變，仍可
送出第 1 題並得到與第二組相同的回應；學生在搶答結束前收到的所有推播與回應都沒有其他組的作答資訊；老師總覽
依序列出兩組並只標示第二組搶答成功；結束後結果只含第二組。

**現況**：本 Phase 開始前，`python -m pytest` 有 9 個預期中的失敗（3 個錯誤碼契約測試、6 個圖表一致性測試），
原因是文件與類別圖已改為新設計、程式尚未修改；本 Phase 完成時必須全部通過。依憲章原則 III，開發者已同意
在這 9 個預期中的失敗下開始本 Phase（2026-11-29）；Phase 9 完成且 `python -m pytest` 全部通過前，本分支
（`fix/003-hide-other-groups-status`）不合併到 main。

### 測試（先改、確認失敗）

- [X] T056 [P] [US3] 新增其他組作答資訊的掃描工具，檔案：tests/support/buzz_helpers.py、tests/unit/test_003_buzz_helpers.py
  （FR-012、FR-013；SC-003；research R-37）：`find_status_leaks(data, other_group_names)` 遞迴掃描資料，回報出現的
  `taken`、`winner_group_name`、`winner`、`submissions`、`is_winner` 欄位，以及任何等於或包含其他組組別名稱的字串，
  路徑格式與 `find_answer_leaks` 相同（例如 `$.questions[0].winner_group_name`）；單元測試涵蓋：乾淨資料回傳空清單、
  每種欄位都被找到、巢狀清單與字典、組別名稱出現在字串中也被找到。
- [X] T057 [P] [US2] 改寫 `BuzzBoard` 單元測試，檔案：tests/unit/test_003_buzz_board.py（FR-008 ~ FR-010、FR-013 ~ FR-015、
  FR-017；AC-002、AC-029 ~ AC-031；data-model）：
  - `record`：其他組送出已有作答的題目 → 保存並排在後面、`version + 1`，不拋出錯誤；同組再送同一題 →
    `ALREADY_SUBMITTED`，不保存、`version` 不變。
  - `winner_of(n)` 為該題第一筆，之後再保存其他組的作答也不改變；`submissions_of(n)` 的順序與 `sequence` 一致。
  - `group_version(group_id)` 開始時為 1、本組每次送出加 1、**其他組送出時不變**。
  - `next_sequence()` 計算所有有效作答（含未搶答成功者）。
  - `to_progress_payload(group_id)` 的鍵**完全等於** `{activity_id, version, questions}`，每題的鍵**完全等於**
    `{number, blank_labels, submitted}`；`version == group_version(group_id)`；同一份總覽對不同組產生不同內容，
    且其中不出現其他組的資訊（以 T056 的 `find_status_leaks` 檢查）。
  - `to_board_payload()` 每題保留 `taken`、`winner_group_name`、`winner`，新增 `submissions`（依 `sequence` 排序，
    每筆含 `is_winner`，只有第一筆為 `true`），`winner` 等於第一筆去掉 `is_winner`。
  - `results()`／`to_result_payload()` 只含每題第一筆，未搶答成功的作答（以標記字串檢查）不出現（AC-031）。
- [X] T058 [P] 更新錯誤碼測試，檔案：tests/unit/test_003_error_codes.py、tests/unit/test_002_error_codes.py
  （FR-019；contracts/http-api.md；research R-28、R-37）：003 新增的錯誤碼清單移除 `QUESTION_ALREADY_TAKEN`，共 11 個，
  與 contracts 錯誤碼表逐字相同；`ALREADY_SUBMITTED` 的訊息為「本組已送出這一題，答案不能修改；請選擇其他題目作答。」；
  `test_002_error_codes.py` 的 `CODES_ADDED_BY_003` 改為 11。
- [X] T059 [P] [US2] 改寫服務層單元測試，檔案：tests/unit/test_003_buzz_service.py、tests/unit/test_003_activity_service.py
  （FR-010、FR-011、FR-013；research R-24、R-37）：
  - `submit` 成功時發布 `buzz.progress` 恰好一次，對象為 `Audience(activity_id, role=STUDENT, group_id=送出者的組別)`，
    payload 為該組的 `to_progress_payload`；發布 `buzz.board`（老師）恰好一次；其他組送出已被搶答的題目也成功。
  - 回應所需的 `version` 為送出者組別的 `group_version`。
  - `get_sheet` 只含本組（`submitted`）且 `version` 為組別 version；`progress_events(session)` 對學生只回傳自己組別的
    `buzz.progress`，對老師回傳 `buzz.board`。
  - `start_buzz` 對活動的**每一組**各發布一次 `buzz.progress`（`Audience` 含該組 `group_id`），不再發布不帶 `group_id`
    的學生事件。
- [X] T060 [P] [US2] 改寫 US2 整合測試，檔案：tests/integration/test_003_us2_submit.py（FR-005 ~ FR-013；AC-002、AC-004、
  AC-012 ~ AC-017、AC-028、AC-029）：
  - AC-002：第一組、第二組先後送出第 1 題 → 兩者都是 200 `{question_number: 1, status: "SUBMITTED", version: 2}`。
  - AC-013：同組另一名學生的 WebSocket 收到 `buzz.progress`，第 3 題 `submitted == true`，payload 沒有
    `winner_group_name`、`taken`。
  - AC-015：只有空白或 201 字被拒後，該組這一題仍為 `submitted == false`。
  - AC-016：`GET /api/buzz/sheet` 每題只有題號、子填空編號與 `submitted`。
  - AC-017：本組已送出再送 → 409 `ALREADY_SUBMITTED`，訊息為新訊息，原答案不變（以老師總覽驗證）。
  - AC-029：第一組送出第 1 題後，第二組送出前 `GET /api/buzz/sheet` 第 1 題仍為 `submitted == false`；第二組送出得到
    200，回應與第一組送出時的回應相同；老師總覽第 1 題的 `submissions` 依序為第一組、第二組。
  - 移除所有 `QUESTION_ALREADY_TAKEN`、`OWN_GROUP_WON` 與「已被第一組搶答」的斷言。
- [X] T061 [P] [US2] 改寫併發測試，檔案：tests/integration/test_003_concurrency.py（FR-008 ~ FR-010；AC-003、AC-012；SC-002；
  research R-23）：6 組同時送出第 r 題、共 20 輪：每輪 6 個都是 200 且 `status == "SUBMITTED"`；老師總覽該題有 6 筆
  `submissions`，`sequence` 互不重複且依序排列，只有第一筆 `is_winner`；結束搶答後 `GET /api/buzz/results` 的
  搶答成功組別與第一筆相同。同一組 3 名學生同時送出同一題：恰好一個 200、其餘為 409 `ALREADY_SUBMITTED`，
  該組在該題只有一筆作答（AC-012）。
- [X] T062 [P] [US3] 撰寫「學生在結束前收到的推播與回應都沒有其他組的作答資訊」測試，檔案：
  tests/integration/test_003_us3_visibility.py（FR-011 ~ FR-013；AC-018、AC-023、AC-029；SC-003；research R-25、R-37）：
  - **推播**：第一組、第三組學生從開始搶答起持續連線；第二組送出第 1 題後，第一組學生再送出第 2 題，第一組學生收到
    的**下一則**訊息必須是自己組別第 2 題的 `buzz.progress`（證明第二組送出時沒有任何事件送到第一組）；第三組學生
    以同樣方式確認沒有收到第二組造成的任何事件。
  - **作答表**：第一組的 `GET /api/buzz/sheet` 在第二組送出前後完全相同（含 `version`）。
  - **回應**：搶答成功的組與未搶答成功的組收到的送出回應，除 `question_number` 與組別 `version` 外完全相同。
  - **全面掃描**：從開始搶答到結束前，每名學生收到的所有 WebSocket 訊息、`GET /api/buzz/sheet`、送出成功與失敗的
    回應（含 `ALREADY_SUBMITTED`、`INCOMPLETE_ANSWER`）、`GET /api/sessions/me`、`GET /api/buzz/results` 的 409 回應，
    以 `find_status_leaks`（其他組的組別名稱）與 `find_answer_leaks`（各組的答案標記）掃描皆為空。
  - **中途加入**（AC-023）：第一、二組都送出第 1 題後，新學生加入第三組，作答表與連線快照第 1 題為
    `submitted == false`，掃描皆為空。
  - **對照組**：同一場活動的老師總覽含 `submissions` 與各組組別名稱，證明掃描方法有效。
- [X] T063 [P] [US4] 改寫老師總覽整合測試，檔案：tests/integration/test_003_us4_board.py（FR-014；AC-020、AC-021、AC-030）：
  AC-030：第二組、第一組、第三組依序送出第 4 題 → `GET /api/teacher/buzz/board` 與老師的 `buzz.board` 推播中，第 4 題
  `submissions` 依序為第二組、第一組、第三組（含答案），只有第二組 `is_winner`；AC-020：每筆有效作答都推播
  `buzz.board`；AC-021：重新整理後仍取得同樣的 `submissions`。
- [X] T064 [P] [US5] 補充結果與重新整理的整合測試，檔案：tests/integration/test_003_us5_sync_results.py（FR-003、FR-015、
  FR-016；AC-022、AC-023、AC-031）：AC-031：第一組、第二組依序送出第 1 題（答案含不同標記）→ 結束後學生
  `GET /api/buzz/results` 與老師總覽的 `winner` 只有第一組，第二組的標記不出現在結果中；AC-022：進行中重新整理後
  的連線快照只含自己組別的 `buzz.progress`。
- [X] T065 [P] 補充 004 的回歸測試，檔案：tests/support/export_helpers.py、tests/integration/test_004_us1_sheet_export.py、
  tests/integration/test_004_us3_csv.py（003 FR-016、AC-031；004 FR-003、FR-011）：`prepare_export_scenario` 新增可選參數，
  在搶答成功的作答之後再保存其他組對同一題的作答；寫回只送出搶答成功的答案（gateway 收到的 `CellWrite` 不含其他組的
  標記），CSV 該題也只含搶答成功的組別與答案。
- [X] T066 [US2] 更新契約測試，檔案：tests/contract/test_003_buzz_contract.py（contracts/http-api.md、websocket.md）：
  `POST /api/buzz/answers` 成功回應的鍵完全等於 `{question_number, status, version}` 且 `status == "SUBMITTED"`；
  `GET /api/buzz/sheet` 每題的鍵完全等於 `{number, blank_labels, submitted}`，另含 `own_group_name`、`status`；
  `buzz.progress` payload 每題的鍵相同；`GET /api/teacher/buzz/board` 每題含 `submissions`，每筆的鍵完全等於
  `{group_id, group_name, nickname, answers, received_at, sequence, is_winner}`。
- [X] T067 [P] 更新成功標準測試，檔案：tests/integration/test_003_sc_005_rejections.py、tests/integration/test_003_sc_001_sync_scale.py
  （SC-001、SC-004、SC-005）：SC-005 的參數移除「已被其他組搶答」，「本組已搶答成功」改為「本組已送出這一題」，並新增
  斷言：送出其他組已搶答的題目會產生作答紀錄（不是被拒絕的情境）；SC-004：送出後推播在 5 秒內到達老師與**同組**
  學生，其他組學生不收到。
- [X] T068 [P] [US2] 改寫前端純函式的 Node 測試，檔案：tests/frontend/view_state.test.mjs（FR-011、FR-013、FR-014、FR-016；
  AC-013、AC-020、AC-030、AC-031；research R-29）：`answerSheetRows` 的狀態只有「未作答」「已送出」，只有已送出的題目
  不可送出，輸出中不出現「本組搶答成功」或「已被」；送出成功訊息為「本組已送出，結果於搶答結束後公布」；
  `mergeProgress` 以 `submitted` 合併且不倒退；`boardRows` 每題依收到順序列出所有作答，第一筆標示「搶答成功」；
  `groupSummaryRows` 列出每組已送出的題號並標示搶答成功的題號；搶答結束後老師畫面只列每題的 `winner`。

### 實作

- [X] T069 [US2] 修改作答總覽，檔案：src/quiz_app/domain/buzz.py（FR-008 ~ FR-010、FR-013 ~ FR-015、FR-017；data-model；
  research R-23、R-37）：`_winners` 改為 `_submissions: dict[int, list[Submission]]`；`record` 只在同組已送出時拋出
  `ALREADY_SUBMITTED`，否則加到該題清單最後並 `version + 1`（**同步、不含 `await`**）；`winner_of` 回傳第一筆；新增
  `submissions_of`、`group_version`；`next_sequence` 計算所有有效作答；`results` 使用 `winner_of`；
  `to_progress_payload(group_id)` 每題只有 `number`、`blank_labels`、`submitted`，`version` 為組別 version；
  `to_board_payload` 每題新增 `submissions`（`to_board_entry()` 加 `is_winner`）。
- [X] T070 [P] 修改錯誤碼，檔案：src/quiz_app/domain/errors.py（FR-019；contracts）：移除 `QUESTION_ALREADY_TAKEN`；
  `ALREADY_SUBMITTED` 的訊息改為「本組已送出這一題，答案不能修改；請選擇其他題目作答。」。
- [X] T071 [US2] 修改服務層，檔案：src/quiz_app/services/buzz_service.py、src/quiz_app/services/activity_service.py（FR-010、
  FR-011、FR-013；research R-24、R-37）：`submit` 成功後以 `Audience(activity_id, role=STUDENT, group_id=送出者的組別)`
  發布該組的 `buzz.progress`，再發布 `buzz.board`；`get_sheet` 與 `progress_events` 只產生學生自己組別的內容；
  `start_buzz` 對每一組各發布一次 `buzz.progress`。
- [X] T072 [US2] 修改送出端點與回應模型，檔案：src/quiz_app/api/buzz_controller.py、src/quiz_app/api/schemas.py（FR-011；
  contracts/http-api.md）：成功回應為 `{question_number, status: "SUBMITTED", version: 送出者組別的 group_version}`，
  不論是否搶答成功都相同。
- [X] T073 [P] [US2] 修改畫面狀態純函式，檔案：src/quiz_app/static/js/view_state.js（FR-011、FR-013、FR-014、FR-016；
  research R-29）：`answerSheetRows`、`mergeProgress` 改用 `submitted`；新增送出成功訊息常數；`boardRows` 列出所有作答
  並標示搶答成功；`groupSummaryRows` 改為每組已送出與搶答成功的題號；`buzzControlState` 的進行中提示不再使用
  「已被搶答」的說法；**不新增函式**：搶答結束後老師畫面沿用既有的 `resultRows`（由呼叫端把總覽每題的 `winner`
  整理成與 `GET /api/buzz/results` 相同的格式，見 T075）。
- [X] T074 [US2] 修改學生作答表，檔案：src/quiz_app/static/js/answer_sheet_view.js、src/quiz_app/static/js/group_waiting_view.js
  （FR-011、FR-013；AC-013、AC-029）：送出成功後把該題標為 `submitted: true` 並顯示「本組已送出，結果於搶答結束後公布」；
  只有本組已送出的題目停用輸入與送出；不再顯示任何其他組的狀態。
- [X] T075 [US4] 修改老師總覽，檔案：src/quiz_app/static/js/buzz_control_panel.js、src/quiz_app/static/js/buzz_result_view.js
  （FR-014、FR-016；AC-020、AC-021、AC-030、AC-031）：進行中每題依收到順序列出所有作答並標示「搶答成功」；搶答結束後
  把總覽每題的 `winner` 整理成與學生結果（`GET /api/buzz/results`）相同的格式
  `{number, kind, winner_group_name, answers}`，再以既有的 `resultRows` 產生表格，**不新增函式**，內容與學生的搶答
  結果相同；確認 `buzz_result_view.js` 仍只使用結果資料。

### 收尾

- [X] T076 執行 `python scripts/verify_diagrams.py`，直到輸出「圖表與程式一致」（憲章原則 VIII）：類別圖已依 research R-37
  更新；若仍有差異，修正程式或更新 `.puml` 並以 `java -jar plantuml.jar -charset UTF-8 "./diagrams/*.puml"` 重新產生 PNG
  （寬高 ≤ 4096 px）。
- [X] T077 執行 `ruff check .`、`ruff format --check .`、`mypy` 並修正所有問題（憲章原則 VII）。
- [X] T078 [P] 更新 README，檔案：README.md：子功能 003 的說明改為「搶答進行中，學生只看得到本組每一題是否已送出，看不到
  其他組的作答狀況與任何答案；已被搶答的題目仍可送出，結果於搶答結束後公布」。
- [X] T079 依修正後的 quickstart 手動驗證，檔案：specs/003-buzz-realtime-sync/checklists/quickstart-validation.md（AC-013、
  AC-018、AC-023、AC-029 ~ AC-031；SC-003）：新增「需求修正後驗證（2026-11-29）」一欄，記錄開發者實際操作情境 1 ~ 13
  的結果，特別是情境 4、5、8、11；只填開發者提供的結果，未操作的標示「未驗證」。
- [X] T080 更新最終回報，檔案：specs/003-buzz-realtime-sync/checklists/test-report.md、specs/003-buzz-realtime-sync/checklists/requirements.md
  （憲章原則 III、VI）：記錄 `python -m pytest` 的指令與通過／失敗數量；AC 對應表加入 AC-030、AC-031，更新 AC-002、AC-003、
  AC-012、AC-013、AC-017、AC-018、AC-029 的測試名稱；錯誤碼數改為 11；requirements.md 的 Notes 補上 2026-11-29 修正與
  AC-030、AC-031。

**Checkpoint**: 執行 Phase 關卡指令並回報結果（必須全部通過，包含本 Phase 開始前的 9 個預期失敗）。

### Phase 9 的相依與平行

- 依賴 Phase 1 ~ 8 已完成的程式；測試先改並確認失敗（T056 ~ T068），再實作（T069 ~ T075），最後收尾（T076 ~ T080）。
- T056 先於 T057、T062（兩者使用 `find_status_leaks`）。
- 實作順序：T069 → T071 → T072；T070 可與 T069 平行；前端 T073 → T074、T075，可與後端平行。
- 同一檔案的任務依編號循序進行：
  - `src/quiz_app/domain/buzz.py`：T069
  - `src/quiz_app/services/buzz_service.py`、`src/quiz_app/services/activity_service.py`：T071
  - `src/quiz_app/api/schemas.py`、`src/quiz_app/api/buzz_controller.py`：T072
  - `src/quiz_app/static/js/view_state.js`：T073 → T074、T075（兩者使用 T073 的函式）
- 平行範例：

```text
Task: "T057 改寫 BuzzBoard 單元測試，檔案：tests/unit/test_003_buzz_board.py"
Task: "T058 更新錯誤碼測試，檔案：tests/unit/test_003_error_codes.py、tests/unit/test_002_error_codes.py"
Task: "T061 改寫併發測試，檔案：tests/integration/test_003_concurrency.py"
Task: "T063 改寫老師總覽整合測試，檔案：tests/integration/test_003_us4_board.py"
Task: "T068 改寫前端純函式的 Node 測試，檔案：tests/frontend/view_state.test.mjs"
```

---

## Phase 10: Convergence

- [X] T081 Rename the US3 wording in the Organization paragraph and the Phase 5 title of specs/003-buzz-realtime-sync/tasks.md from「看不到其他組的答案」to「看不到其他組的作答狀況」per spec US-03 (partial)
- [X] T082 Update the stale `ACTIVE_FEATURES` statements in specs/003-buzz-realtime-sync/research.md (R-30) and specs/003-buzz-realtime-sync/plan.md (source tree note for scripts/verify_diagrams.py) to the current `("001", "002", "003", "004")` per plan: research R-30 (partial)
- [X] T083 Extend the Notes of specs/003-buzz-realtime-sync/tasks.md so that new student-visible fields also require updating `find_status_leaks` (T056) and the visibility tests (T062) per FR-012, FR-013 (partial)
- [X] T084 State in specs/003-buzz-realtime-sync/contracts/http-api.md that `POST /api/teacher/buzz/start` publishes `buzz.progress` once per group (`Audience(activity_id, STUDENT, group_id)`) per FR-013, research R-37 (partial)
- [X] T085 Update the stale comments in src/quiz_app/static/js/group_waiting_view.js and src/quiz_app/static/js/teacher_console_view.js that still describe「已被搶答／搶到的組別」for students and the old teacher overview per FR-013, FR-014 (contradicts)
- [X] T086 Note in specs/003-buzz-realtime-sync/plan.md (section「2026-11-29 需求修正」and Constitution Check VIII) that the expected `verify_diagrams.py` differences were resolved when Phase 9 completed per plan: 2026-11-29 需求修正 (partial)
