# Implementation Plan: 子功能 003：搶答流程與即時同步

**Branch**: `003-buzz-realtime-sync` | **Date**: 2026-11-25（2026-11-29 依 spec 需求修正更新，分支
`fix/003-hide-other-groups-status`） | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/003-buzz-realtime-sync/spec.md`

## Summary

老師在已匯入題目的「準備中」活動開始搶答，所有題目同時開放；學生代表組別送出答案，不論其他組是否已送出同一題
都可以送出，每組每題一次。伺服器保存每一筆有效作答與收到的順序，每題最先收到的組別即搶答成功；老師即時看到
每題所有組的作答（依收到順序，第一筆標示搶答成功），學生在搶答結束前只看到本組每一題「未作答／已送出」，看不到
其他組的任何作答狀況；老師結束搶答後，所有人看到只含搶答成功作答的搶答結果。活動階段在所有畫面即時同步。

技術做法：

- **延續 001、002**：FastAPI、單一事件迴圈、記憶體儲存、`sessionStorage` token、`RoleGuard`、`DomainError`、
  `ConnectionHub`／`Audience` 推播、`activity.state_changed` 與 version 規則，不另起爐灶。
- **送出答案走 HTTP**（`POST /api/buzz/answers`），不使用 001 預留的 `buzz.submit`：錯誤格式、權限與測試都沿用
  既有做法（research R-22）。
- **不可分割的判定**：服務方法同步、不含 `await`，依事件迴圈處理順序判定；以非同步用戶端的併發測試驗證
  （research R-23）。
- **可見性由伺服器把關**：學生的推播與回應只用白名單欄位產生，搶答結束前不含任何答案（research R-25）。
- **學生看不到其他組的作答狀況**（2026-11-29 需求修正，research R-37）：`buzz.progress` 改為依組別推播、只含本組
  每題是否已送出；學生使用組別專屬的 version；送出回應不區分搶答成敗；移除 `QUESTION_ALREADY_TAKEN`。
- **結果供 004 沿用**：`BuzzBoard.results()` 只取每題第一筆作答，以子填空編號對應 002 的填空位置（research
  R-27），004 不需修改。

## Technical Context

**Language/Version**: Python 3.11+（本機 3.14）；前端為瀏覽器原生 JavaScript（ES modules）

**Primary Dependencies**: 沿用 001、002（`fastapi`、`uvicorn[standard]`、`pydantic-settings`、`google-auth`、
`requests`；開發 `pytest`、`httpx`、`ruff`、`mypy`、`types-requests`）。**不新增套件**；併發測試使用 `httpx` 已有的
`AsyncClient` 與 `ASGITransport`。

**Storage**: 伺服器記憶體（`BuzzRepository`，以 `activity_id` 為鍵）；重新啟動即清空

**Testing**: `python -m pytest`（單一指令，含 `node --test` 前端測試與圖表一致性測試）；併發測試以
`asyncio.run` 搭配 `httpx.AsyncClient(transport=ASGITransport(app))`

**Target Platform**: Windows 11 本機；新版 Chromium／Firefox；一位老師、約 40 名學生的分頁

**Project Type**: Web 應用（沿用 001 的單一 Python 套件）

**Performance Goals**: 階段切換與搶答結果在 5 秒內到達所有畫面（設計目標 < 1 秒，SC-001、SC-004）；送出者在 2 秒
內得到結果；每次送出的伺服器處理為記憶體操作（< 1 毫秒）

**Constraints**:

- 單一 worker、單一事件迴圈（001 R-05）；判定路徑不得有 `await`。
- 只監聽 127.0.0.1；所有訊息為繁體中文。
- 搶答結束前，學生端的任何回應與推播都不得含答案內容，也不得透露其他組的作答狀況——包括推播的有無、時機與
  version 的變化（FR-012、FR-013，research R-25、R-37）。

**Scale/Scope**: 每場 2～20 組、約 40 名學生、50 題以內；新增 6 個 HTTP 端點、2 種推播事件、3 個前端模組

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| 原則 | 本計畫的做法 | Phase 0 前 | Phase 1 後 |
|------|--------------|:---:|:---:|
| I. 品質與錯誤處理 | 答案在伺服器驗證（未填寫、只有空白、超過 200 字、答案數不符）；11 個新錯誤碼（2026-11-29 移除 `QUESTION_ALREADY_TAKEN`）各有說明問題與修正方式的繁體中文訊息，`details` 指出哪個子填空；前端一律顯示 `message` 與 `details`（R-28） | ✅ | ✅ |
| II. 機敏資料 | 不新增任何機敏設定；送出者的 session token 只在伺服器內使用，不出現在任何回應、推播或 log | ✅ | ✅ |
| III. 測試標準 | 每條 AC 至少一個測試（名稱含 `003_ac_###`）；併發判定以非同步用戶端測 20 輪；可見性以遞迴掃描與標記字串測試；每個 Phase 回報 `python -m pytest` 結果（R-23、R-25、R-30） | ✅ | ✅ |
| IV. 伺服器為唯一權威 | 「誰最快」以伺服器處理順序與 `Clock` 判定，請求不接受時間欄位；角色與活動階段每次請求在伺服器檢查；學生可見範圍由伺服器白名單產生、依組別推播，不靠畫面隱藏（R-37）；每個受保護端點都有未授權測試 | ✅ | ✅ |
| V. 不硬編碼位置 | 本子功能不讀寫試算表；結果以子填空編號對應 002 依內容定位的填空位置，供 004 寫回（R-27） | ✅（不適用） | ✅ |
| VI. 可追溯性 | spec 的 FR／AC 已編號；contracts 的檢查順序表標註 AC；tasks 將標註 FR／AC | ✅ | ✅ |
| VII. 程式碼風格 | 沿用 001：snake_case、型別標註、`mypy --strict`；JS camelCase；文件繁體中文、識別字英文 | ✅ | ✅ |
| VIII. PlantUML 設計優先 | 以 `diagrams/003-*.puml` 為藍圖；送出通道改為 HTTP 等規劃調整已先更新 `.puml` 並重新產生 PNG（全部 < 4096 px）；003 圖表在程式完成前作為參考圖，Polish 階段啟用雙向驗證（R-30）。2026-11-29 修正同樣先更新 `.puml` 與 PNG；003 已啟用雙向驗證，因此在程式依新設計修改完成前，`verify_diagrams.py` 會回報類別圖與程式的差異（見下方「2026-11-29 需求修正」）；Phase 9 完成後已一致 | ✅ | ✅ |

**結果**：全部通過，沒有違規或例外。

## 設計藍圖（憲章原則 VIII）

### 本次規劃對圖表的調整

| 圖表 | 調整內容 | 原因 |
|------|----------|------|
| 組件圖、類別圖、送出答案時序圖 | 送出答案改為 `AnswerSheetView → BuzzController（POST /api/buzz/answers）`；移除 `MessageRouter` 的 `buzz.submit` 與 `buzz.ack` | R-22 |
| 類別圖 | `EventType` 新增 `BUZZ_PROGRESS = "buzz.progress"`、`BUZZ_BOARD = "buzz.board"`；移除 `BUZZ_UPDATED`、`BUZZ_ACK` | R-24：學生與老師的事件分開，學生事件一定不含答案 |
| 類別圖 | 移除 `GroupQuestionStatus`；新增 `BuzzQuestion`、`BuzzGroup`、`QuestionResult`；`BuzzBoard` 新增 `version`、`question()`、`next_sequence()`、`results()`，payload 方法改為 `to_progress_payload`／`to_board_payload`／`to_result_payload` | R-24、R-25、R-27：學生內容對所有組相同，本組狀態由前端比對組別得出 |
| 類別圖 | `Activity` 新增 `started_at`、`results_available()`；`ActivityRepository` 新增 `find_latest_activity()`；`Submission` 新增 `group_name` 與 `to_board_entry()` | R-26、R-27 |
| 類別圖、時序圖 | `ErrorCode` 改為 12 個：新增 `BUZZ_ALREADY_STARTED`、`BUZZ_NOT_STARTED`、`BUZZ_ENDED`，`RESULTS_NOT_AVAILABLE` 定為 409 | R-28 |
| 時序圖 | 學生作答表改為 `GET /api/buzz/sheet`；HTTP 狀態碼定案 | contracts |

### 2026-11-29 需求修正（spec Clarifications Session 2026-11-29、research R-37）

**圖表調整**（先改 `.puml` 再重新產生 PNG）：

| 圖表 | 調整內容 |
|------|----------|
| 類別圖 | `BuzzBoard` 新增 `submissions_of()`、`group_version()`，`to_progress_payload(group_id)` 加上參數，`record` 說明改為只拒絕同組重複；`Submission` 改為「每組每題最多一筆、同一題可有多組」；`ErrorCode` 移除 `QUESTION_ALREADY_TAKEN`；`buzz.progress` 依組別推播 |
| 組件圖 | `AnswerSheetView` 與 `BuzzService` 的註解改為「只含本組是否已送出」「依組別推播」 |
| 送出答案時序圖 | 移除「已被其他組搶到」分支；所有有效作答都保存；`buzz.progress` 只送給送出者的組別；回應為 `SUBMITTED`，畫面顯示「本組已送出，結果於搶答結束後公布」 |
| 階段同步時序圖 | 開始搶答時依組別推播 `buzz.progress`；初始快照只含自己的組別 |
| 結果時序圖 | 作答表只含本組是否已送出；老師總覽含所有作答；結果只含每題第一筆 |

004 的圖表不受影響：004 只使用 `BuzzBoard.results()` 與 `QuestionResult.winner`，兩者的意義不變。

**程式與測試需要的修改**（供 `/speckit-tasks` 參考，本次 plan 不修改程式）：

| 位置 | 修改 |
|------|------|
| `domain/buzz.py` | `_winners` 改為 `_submissions`；`record`、`winner_of`、`next_sequence`、`results` 依新規則；新增 `submissions_of`、`group_version`；`to_progress_payload(group_id)`；`to_board_payload` 每題加 `submissions` |
| `domain/errors.py` | 移除 `QUESTION_ALREADY_TAKEN`；`ALREADY_SUBMITTED` 改為新訊息 |
| `services/buzz_service.py` | 送出回應 `SUBMITTED` 與組別 version；`buzz.progress` 只推給送出者的組別；作答表與連線快照只含自己的組別 |
| `services/activity_service.py` | 開始搶答時依組別推播 `buzz.progress` |
| `api/schemas.py`、`api/buzz_controller.py` | 送出回應的 `status` 改為 `SUBMITTED` |
| `static/js/view_state.js`、`answer_sheet_view.js`、`buzz_control_panel.js` | 作答表狀態「未作答／已送出」與送出成功訊息；老師總覽列出所有作答並標示搶答成功；結束後只顯示 `winner` |
| `tests/` | 依 research R-23、R-25、R-37 修改判定、併發、可見性、錯誤碼、契約與前端測試；新增 AC-030、AC-031 的測試；004 中檢查錯誤碼總數的測試同步調整 |

在程式改完之前，003 已啟用的 `verify_diagrams.py` 會回報類別圖與程式的差異（例如 `submissions_of`、
`group_version` 尚未實作），屬預期情況，於實作完成時消除。**已消除**：tasks Phase 9 完成後，
`verify_diagrams.py` 輸出「圖表與程式一致」，`python -m pytest` 697 passed。

### 圖表與程式對應

| 圖表元素 | 程式位置 |
|----------|----------|
| BuzzControlPanel | `src/quiz_app/static/js/buzz_control_panel.js` |
| AnswerSheetView | `src/quiz_app/static/js/answer_sheet_view.js` |
| BuzzResultView | `src/quiz_app/static/js/buzz_result_view.js` |
| BuzzController | `src/quiz_app/api/buzz_controller.py`（FastAPI `APIRouter`） |
| BuzzService | `src/quiz_app/services/buzz_service.py` |
| BuzzRepository | `src/quiz_app/repositories/buzz_repository.py` |
| BuzzQuestion／BuzzGroup／BlankAnswer／Submission／QuestionResult／BuzzBoard | `src/quiz_app/domain/buzz.py` |

### 001、002 元素的擴充

| 元素 | 擴充內容 |
|------|----------|
| `Activity`（`domain/models.py`） | `started_at`、`start(now)`、`results_available()`；`to_state_payload()` 加 `results_available` |
| `ActivityRepository` | `find_latest_activity()` |
| `ActivityService` | `start_buzz()`、`end_buzz()`；依賴 `QuestionRepository`、`BuzzRepository` |
| `InputValidator` | `validate_answers(question, answers)` |
| `ErrorCode`（`domain/errors.py`） | 11 個新錯誤碼與訊息（contracts；2026-11-29 移除 `QUESTION_ALREADY_TAKEN`） |
| `EventType`（`realtime/events.py`） | `BUZZ_PROGRESS`、`BUZZ_BOARD` |
| `ActivityStateView`（`api/schemas.py`） | `results_available` |
| `main.py` | 組裝 `BuzzRepository`、`BuzzService`；掛載 `buzz_controller.router`；註冊 `buzz.progress`／`buzz.board` 連線快照 |
| `TeacherConsoleView`（`teacher_console_view.js`、`teacher.html`） | 掛上 `BuzzControlPanel`；沒有目前活動時顯示最近一場的結果 |
| `GroupWaitingView`（`group_waiting_view.js`、`student.html`） | 依階段切換等待／作答／結果 |
| `ViewState`（`view_state.js`） | `buzzControlState`、`shouldEndBuzz`、`answerSheetRows`、`mergeProgress`、`boardRows`、`groupSummaryRows`、`resultRows`；`waitingViewReaction` 新增 `"show_answer_sheet"`、`"show_results"` |
| `RealtimeClient`（`realtime_client.js`） | 不變（依事件類型分派 handler） |

## Project Structure

### Documentation (this feature)

```text
specs/003-buzz-realtime-sync/
├── spec.md
├── plan.md              # 本文件
├── research.md          # Phase 0：R-22 ~ R-30
├── data-model.md        # Phase 1
├── quickstart.md        # Phase 1
├── contracts/
│   ├── http-api.md      # 6 個端點、檢查順序、11 個錯誤碼
│   └── websocket.md     # activity.state_changed 擴充、buzz.progress、buzz.board
├── checklists/
│   └── requirements.md
└── tasks.md             # Phase 2（/speckit-tasks 產生）

diagrams/
├── 003-component.puml / .png
├── 003-class.puml / .png
├── 003-sequence-phase-sync.puml / .png
├── 003-sequence-submit-answer.puml / .png
└── 003-sequence-view-results.puml / .png
```

### Source Code (repository root)

只列出新增（＋）與修改（～）的檔案：

```text
～ scripts/verify_diagrams.py          # Polish 階段：ACTIVE_FEATURES 加入 "003"（目前為 001 ~ 004）

src/quiz_app/
～ main.py                             # 組裝與連線快照
├── domain/
│   ～ models.py                       # Activity.started_at、start()、results_available()
│   ～ errors.py                       # 11 個錯誤碼
│   ＋ buzz.py                         # BuzzQuestion, BuzzGroup, BlankAnswer, Submission, QuestionResult, BuzzBoard
├── services/
│   ～ activity_service.py             # start_buzz、end_buzz
│   ～ input_validator.py              # validate_answers
│   ＋ buzz_service.py
├── repositories/
│   ～ activity_repository.py          # find_latest_activity
│   ＋ buzz_repository.py
├── realtime/
│   ～ events.py                       # BUZZ_PROGRESS、BUZZ_BOARD
├── api/
│   ～ schemas.py                      # results_available、SubmitAnswerRequest 與回應模型
│   ＋ buzz_controller.py
└── static/
    ～ teacher.html、student.html、css/app.css
    └── js/
        ＋ buzz_control_panel.js、answer_sheet_view.js、buzz_result_view.js
        ～ teacher_console_view.js、group_waiting_view.js、view_state.js

tests/
├── support/
│   ＋ buzz_helpers.py                 # 建立已匯入題目的活動、學生加入、開始搶答、非同步用戶端
├── unit/
│   ＋ test_003_activity_start.py      # Activity.start、results_available、to_state_payload
│   ＋ test_003_buzz_board.py          # record 判定、version、三種 payload、results
│   ＋ test_003_validate_answers.py
│   ＋ test_003_buzz_service.py
│   ＋ test_003_error_codes.py         # 與 contracts 逐字相同
│   ＋ test_003_atomicity.py           # submit／record 不是 coroutine
│   ＋ test_003_activity_service.py    # start_buzz／end_buzz
├── integration/
│   ＋ test_003_us1_phase.py           # AC-001、AC-006、AC-008 ~ AC-011
│   ＋ test_003_us2_submit.py          # AC-002 ~ AC-004、AC-012 ~ AC-017、AC-028、AC-029
│   ＋ test_003_concurrency.py         # AC-003、AC-012、SC-002（20 輪併發）
│   ＋ test_003_us3_visibility.py      # AC-005、AC-018、AC-019；學生資料不含答案與其他組的作答狀況（R-25、R-37）
│   ＋ test_003_us4_board.py           # AC-020、AC-021、AC-030
│   ＋ test_003_us5_sync_results.py    # AC-007、AC-022 ~ AC-027、AC-031
├── contract/
│   ＋ test_003_buzz_contract.py
└── frontend/
    ～ view_state.test.mjs             # ViewState 的 003 純函式與 waitingViewReaction
```

**Structure Decision**：沿用 001 的單一 Python 套件與分層。新的領域物件集中在 `domain/buzz.py`；送出、總覽、結果
都在 `BuzzService`；階段轉換放在 001 的 `ActivityService`，讓「活動狀態只在一處改變」。

## 實作階段與測試關卡（供 /speckit-tasks 參考）

每個 Phase 結束時執行 `python -m pytest` 並回報結果，全部通過才進入下一個 Phase（憲章原則 III）。

| Phase | 內容 | 對應 |
|-------|------|------|
| 1 Setup | 錯誤碼、`EventType`、測試輔助（`buzz_helpers.py`） | 憲章 I、III |
| 2 Foundation | `domain/buzz.py`、`Activity` 擴充、`BuzzRepository`、`find_latest_activity`、`validate_answers` | FR-007 ~ FR-010、FR-017、FR-018 |
| 3 US-01（P1） | `start_buzz`／`end_buzz`、老師端點、`BuzzControlPanel` 的開始與結束、`activity.state_changed` 擴充 | FR-001 ~ FR-004；AC-001、AC-006、AC-008 ~ AC-011 |
| 4 US-02（P1） | `BuzzService.submit`、`POST /api/buzz/answers`、`GET /api/buzz/sheet`、`buzz.progress`、`AnswerSheetView`、併發測試 | FR-005 ~ FR-011、FR-013；AC-002 ~ AC-004、AC-012 ~ AC-017、AC-028、AC-029 |
| 5 US-03（P1） | 可見性測試（推播與回應不含答案）、學生存取限制 | FR-012；AC-005、AC-018、AC-019 |
| 6 US-04（P2） | `buzz.board`、`GET /api/teacher/buzz/board`、老師總覽表 | FR-014；AC-020、AC-021、AC-030 |
| 7 US-05（P2） | 連線快照、`results_available`、`GET /api/buzz/results`、`BuzzResultView`、老師結束後看結果、001 等待畫面調整 | FR-003、FR-004、FR-015、FR-016、FR-018；AC-007、AC-022 ~ AC-027、AC-031 |
| 8 Polish | SC-001、SC-004、SC-005 測試（SC-002 已由 Phase 4 的併發測試涵蓋）、`verify_diagrams.py` 啟用 003、ruff／mypy、README、quickstart 手動驗證、最終報告 | SC-001 ~ SC-005；憲章 VII、VIII |

## Complexity Tracking

憲章檢查沒有違規，也沒有例外。
