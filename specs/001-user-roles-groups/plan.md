# Implementation Plan: 子功能 001：使用者角色與組別

**Branch**: `001-user-roles-groups` | **Date**: 2026-11-24 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-user-roles-groups/spec.md`

## Summary

本子功能讓使用者以「老師」或「學生」身分進入課堂搶答系統。老師以通行碼進入後建立活動並設定 2～20
個組別；學生以 6 碼活動代碼、暱稱與組別加入；老師即時看到各組在線人數與暱稱。同一時間只有一場活動，
建立新活動需確認，舊活動結束時學生畫面會即時收到通知。

技術做法：

- **後端**：FastAPI，只監聽 127.0.0.1，所有資料存在記憶體。
- **前端**：伺服器直接提供的 HTML＋原生 JavaScript。
- **分頁身分**：以 `sessionStorage` 的 token 識別每個分頁（FR-019）。
- **即時通訊**：每個分頁一條 WebSocket，heartbeat 與所有推播都走這條連線。
- **擴充性**：推播機制以 `EventPublisher`／`MessageRouter`／`activity.state_changed` 為擴充點，
  後續的搶答、階段同步與 Google Sheets 匯入匯出可直接沿用，不需重構（research R-03、R-11）。

## Technical Context

**Language/Version**: Python 3.11+（本機為 3.14）；前端為瀏覽器原生 JavaScript（ES modules）

**Primary Dependencies**:

- 執行期：`fastapi`、`uvicorn[standard]`（含 WebSocket 支援）、`pydantic-settings`（讀 `.env`）
- 開發與測試：`pytest`、`httpx`（FastAPI `TestClient`）、`ruff`、`mypy`
- 前端：無第三方套件、無建置工具

**Storage**: 伺服器記憶體（dict／set），重新啟動即清空；不使用資料庫或檔案

**Testing**:

- 後端：`python -m pytest`（unit／integration／contract）
- 前端純邏輯：`node --test`（Node.js 22.12 以上的內建測試，無相依套件、無 package.json），由
  `tests/frontend/test_node_suite.py` 在 pytest 中呼叫
- **單一測試指令**：`python -m pytest`（憲章原則 III）
- 圖表一致性：`python scripts/verify_diagrams.py`

**Target Platform**: Windows 11 本機（亦可在 macOS／Linux 執行）；新版 Chromium／Firefox

**Project Type**: Web 應用（單一 Python 套件，同時提供 API、WebSocket 與靜態前端）

**Performance Goals**:

- 推播（加入、離開、活動結束）在 5 秒內到達，設計目標小於 1 秒。
- 逾時離線在 35 秒內反映（30 秒逾時加 1 秒掃描）。
- 40 個同時連線的學生身分人數 100% 正確（SC-003）。

**Constraints**:

- 只監聽 127.0.0.1，不對外部署。
- uvicorn 必須以單一 worker 執行（記憶體狀態）。
- 機敏資料只放 `.env`。
- 所有使用者看到的訊息為繁體中文。

**Scale/Scope**: 一場課最多約 40 名學生、6～20 組、1 位老師；4 個畫面、9 個 HTTP 端點、1 個 WebSocket 端點

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| 原則 | 本計畫的做法 | Phase 0 前 | Phase 1 後 |
|------|--------------|:---:|:---:|
| I. 品質與錯誤處理 | 兩層驗證（Pydantic＋`InputValidator`）；統一的 `DomainError` 格式與繁體中文訊息；Pydantic 422 也轉成中文；前端一律顯示 `message`（research R-07、contracts 錯誤碼表） | ✅ | ✅ |
| II. 機敏資料 | `TEACHER_PASSCODE` 只從 `.env` 讀取；repo 只有 `.env.example`；`.env` 已在 `.gitignore`；token 與通行碼不寫入 log、不放 URL（R-01、R-06） | ✅ | ✅ |
| III. 測試標準 | 每條 AC 至少一個整合測試，名稱含 AC 編號；每個服務都有正常與邊界案例的單元測試；以假時鐘測 30 秒邊界；前端 `node --test` 由 pytest 包裝，全部測試以單一指令 `python -m pytest` 執行；每個 Phase 結束時回報結果；每個受保護端點都有未授權請求測試（R-09） | ✅ | ✅ |
| IV. 伺服器為唯一權威 | 角色、活動狀態、在線判定與時間全由伺服器決定；`/teacher` 只是外殼，資料只經 `RoleGuard` 保護的 API；`Clock` 介面（R-02、R-04、R-05） | ✅ | ✅ |
| V. 不硬編碼位置 | 本子功能不讀寫外部文件；後續 Google Sheets 以 `GuidedNotesGateway` 隔離並依內容標記定位（R-11） | ✅（不適用） | ✅ |
| VI. 可追溯性 | spec 已編號 FR／AC；本計畫與 contracts 標註 FR／AC；測試名稱含 AC 編號；tasks 將標註需求編號 | ✅ | ✅ |
| VII. 程式碼風格 | Python 以 snake_case／PascalCase 並加型別標註，`mypy --strict` 檢查；JS 以 camelCase；文件為繁體中文、識別字為英文。**JS 型別標註豁免**：純 JavaScript 不支援原生型別標註，依原則 VII「所選語言支援時」豁免，不要求 JSDoc | ✅ | ✅ |
| VIII. PlantUML 設計優先（憲章 1.0.1） | 以 `diagrams/` 為藍圖：模組對應見下方「圖表與程式對應」；技術選型造成的調整已更新 `.puml` 並以 `java -jar plantuml.jar -charset UTF-8 "./diagrams/*.puml"` 重新產生 PNG，全部小於 4096 px；實作後以 `verify_diagrams.py` 雙向驗證（R-10） | ✅ | ✅ |

**結果**：全部通過，沒有違規或例外（依憲章 1.0.1 重新檢查，2026-11-24）。

## 設計藍圖（憲章原則 VIII）

### 本次規劃對圖表的調整

技術選型確定後，以下調整已同步到 `.puml` 並重新產生 PNG：

| 圖表 | 調整內容 | 原因 |
|------|----------|------|
| 全部 | 方法與屬性改為 snake_case，型別改為 Python 型別標註 | 讓圖表與 Python 程式名稱完全一致，便於自動驗證 |
| 組件圖 | 新增 `ViewState`（前端畫面狀態判斷的純函式，可用 `node --test` 驗證） | /speckit-analyze 第二輪（M1）：前端模組需出現在組件圖 |
| 組件圖 | 新增 `TabIdentity`、`RealtimeClient`、`RealtimeGateway`、`MessageRouter`、`ConnectionHub`、`PresenceSweeper`、`Clock`、`Settings`；依 api／realtime／services／repositories／infra 分組 | WebSocket 即時通訊與分頁 token（使用者指定） |
| 類別圖 | 新增 realtime 套件（`EventType`、`ServerEvent`、`Audience`、`EventPublisher`、`ConnectionHub`、`MessageRouter`、`PresenceSweeper`）、infra 套件（`Clock`、`Settings`）、`DomainError`、`SessionStore`；`Session` 以 `token` 識別；`Activity` 加 `version`、`groups`、`to_state_payload()`；`MembershipService` 加 `get_joinable_activity`、`get_participant`、`expire_stale` | 推播擴充點、錯誤格式、記憶體儲存 |
| 類別圖 | 版面引擎由 smetana 改為 ELK | smetana 版面寬 5465 px，超過 PlantUML 預設上限 4096 px 會被裁切（憲章 1.0.1 允許） |
| 類別圖 | 新增 `SystemClock`、`ErrorCode`（`DomainError.code` 改為此型別）、`RealtimeGateway`（`auth_timeout_seconds`、`add_snapshot_provider`、`handle`）；排名邏輯改為靜態方法 `GroupRosterEntry.from_activity` | /speckit-analyze 發現程式會有圖表沒有的元素（C1）；R-10 改為雙向比對 |
| 時序圖 ×3 | heartbeat 改走 WebSocket（每 10 秒）；人數改為推播 `roster.updated`，不再輪詢；活動結束以 `activity.state_changed` 推播；HTTP 呼叫標示實際路徑與 Bearer token；學生加入前先取得組別清單 | 使用者指定 WebSocket；contracts |

### 圖表與程式對應

| 圖表元素 | 程式位置 |
|----------|----------|
| RoleEntryView／TeacherConsoleView／StudentJoinView／GroupWaitingView | `src/quiz_app/static/js/role_entry_view.js`、`teacher_console_view.js`、`student_join_view.js`、`group_waiting_view.js` |
| TabIdentity／RealtimeClient | `src/quiz_app/static/js/tab_identity.js`、`realtime_client.js` |
| ViewState | `src/quiz_app/static/js/view_state.js` |
| AuthController／ActivityController／JoinController | `src/quiz_app/api/auth_controller.py`、`activity_controller.py`、`join_controller.py`（FastAPI `APIRouter`） |
| RoleGuard | `src/quiz_app/services/role_guard.py` |
| AuthService／ActivityService／MembershipService／InputValidator | `src/quiz_app/services/*.py`（檔名為 snake_case 的類別名稱） |
| SessionStore／ActivityRepository／ParticipantRegistry | `src/quiz_app/repositories/*.py` |
| RealtimeGateway／MessageRouter／ConnectionHub／PresenceSweeper | `src/quiz_app/realtime/gateway.py`、`message_router.py`、`connection_hub.py`、`presence_sweeper.py` |
| EventType／ServerEvent／Audience／EventPublisher | `src/quiz_app/realtime/events.py` |
| Role／ActivityStatus／Session／Activity／Group／Participant／GroupRosterEntry | `src/quiz_app/domain/enums.py`、`models.py` |
| ValidationError／DomainError／ErrorCode | `src/quiz_app/domain/errors.py` |
| Clock／SystemClock／Settings | `src/quiz_app/infra/clock.py`、`settings.py` |
| LocalConfig | repo 根目錄 `.env`（不進版控）、`.env.example` |

## Project Structure

### Documentation (this feature)

```text
specs/001-user-roles-groups/
├── spec.md
├── plan.md              # 本文件
├── research.md          # Phase 0：設計決策 R-01 ~ R-11
├── data-model.md        # Phase 1：實體、狀態轉換、驗證規則
├── quickstart.md        # Phase 1：安裝、啟動、測試、手動驗證情境
├── contracts/
│   ├── http-api.md      # Phase 1：HTTP 端點與錯誤碼
│   └── websocket.md     # Phase 1：WebSocket 訊息與推播對象
├── checklists/
│   └── requirements.md
└── tasks.md             # Phase 2（/speckit-tasks 產生，本指令不建立）

diagrams/                # 藍圖（憲章原則 VIII）
├── 001-component.puml / .png
├── 001-class.puml / .png
├── 001-sequence-create-activity.puml / .png
├── 001-sequence-student-join.puml / .png
└── 001-sequence-roster-and-guard.puml / .png
```

### Source Code (repository root)

```text
pyproject.toml                 # 套件與相依（runtime／dev）、pytest／ruff／mypy 設定
.env.example                   # TEACHER_PASSCODE=CHANGE_ME、APP_HOST、APP_PORT
scripts/
└── verify_diagrams.py         # 圖表與程式一致性檢查（R-10）

src/quiz_app/
├── __main__.py                # python -m quiz_app：載入 Settings、檢查監聽位址、以單一 worker 啟動 uvicorn
├── main.py                    # create_app()：組裝相依、掛載 routers／static／WebSocket、lifespan 啟停 PresenceSweeper
├── domain/
│   ├── enums.py               # Role, ActivityStatus
│   ├── models.py              # Session, Activity, Group, Participant, GroupRosterEntry
│   └── errors.py              # ValidationError, DomainError, ErrorCode
├── services/
│   ├── input_validator.py
│   ├── auth_service.py
│   ├── role_guard.py
│   ├── activity_service.py
│   └── membership_service.py
├── repositories/
│   ├── session_store.py
│   ├── activity_repository.py
│   └── participant_registry.py
├── realtime/
│   ├── events.py              # EventType, ServerEvent, Audience, EventPublisher（Protocol）
│   ├── connection_hub.py
│   ├── message_router.py
│   ├── gateway.py             # RealtimeGateway：/ws
│   └── presence_sweeper.py
├── api/
│   ├── deps.py                # 解析 Bearer token、注入服務
│   ├── schemas.py             # Pydantic request／response 模型
│   ├── error_handlers.py      # DomainError／RequestValidationError → 統一錯誤格式
│   ├── auth_controller.py
│   ├── activity_controller.py
│   └── join_controller.py
├── infra/
│   ├── clock.py               # Clock（Protocol）、SystemClock
│   └── settings.py            # Settings（pydantic-settings）
├── integrations/
│   └── __init__.py            # 預留：後續 Google Sheets（GuidedNotesGateway），本子功能不實作
└── static/
    ├── index.html             # RoleEntryView
    ├── teacher.html           # TeacherConsoleView
    ├── student.html           # StudentJoinView + GroupWaitingView
    ├── css/app.css
    └── js/
        ├── api_client.js      # fetch 包裝：自動帶 Bearer token、統一錯誤顯示
        ├── view_state.js      # 純函式：teacherPageState、waitingViewReaction（可用 node --test 測試）
        ├── tab_identity.js
        ├── realtime_client.js
        ├── role_entry_view.js
        ├── teacher_console_view.js
        ├── student_join_view.js
        └── group_waiting_view.js

tests/
├── conftest.py                # FakeClock、app／client 夾具、建立老師／學生 token 的輔助函式
├── unit/                      # InputValidator、Activity、MembershipService、ActivityService、MessageRouter、ConnectionHub
├── integration/               # 每條 AC 的 HTTP 與 WebSocket 測試、SC-003 的 40 人測試
├── contract/                  # 回應格式與錯誤碼符合 contracts/
└── frontend/                  # *.test.mjs（tab_identity、realtime_client、view_state）＋ test_node_suite.py（由 pytest 呼叫 node --test）
```

**Structure Decision**：採用單一 Python 套件（`src/quiz_app/`）。FastAPI 同時提供 API、WebSocket 與
`static/` 前端，因為前端不需建置工具，拆成獨立 frontend 專案沒有好處。套件內依圖表的組件分組
（api／realtime／services／repositories／domain／infra），每個 `.puml` 元素都有固定位置（見上方對應表）。
`integrations/` 為後續 Google Sheets 子功能預留。

## 實作階段與測試關卡（供 /speckit-tasks 參考）

依憲章原則 III，每個 Phase 結束時執行下列**單一**指令並回報結果，全部通過才進入下一個 Phase：

```powershell
python -m pytest
```

前端的 `node --test` 測試由 `tests/frontend/test_node_suite.py` 自動執行（research R-09）。

| Phase | 內容 | 對應 |
|-------|------|------|
| 1 Setup | `pyproject.toml`、`.env.example`、套件骨架、`infra/`、錯誤處理器、測試夾具 | 憲章 I、II |
| 2 Foundation | domain 模型、repositories、`InputValidator`、`SessionStore`、`RoleGuard`、`EventPublisher`／`ConnectionHub`／`MessageRouter`／`RealtimeGateway` | FR-001、FR-019、FR-014 |
| 3 US-01（P1） | 老師進入、建立活動（含確認與結束舊活動）、目前活動、老師畫面 | FR-002 ~ FR-005；AC-005 ~ AC-008、AC-027、AC-029 |
| 4 US-02（P2） | 學生進入、組別清單、加入、換組、離開、heartbeat、活動結束通知、學生畫面、`TabIdentity` | FR-006 ~ FR-009、FR-013 ~ FR-017、FR-021、FR-022；AC-001、AC-002、AC-004、AC-009 ~ AC-011、AC-015 ~ AC-017、AC-019、AC-020、AC-023、AC-028、AC-030 |
| 5 US-03（P3） | 組別列表、`roster.updated` 推播、`PresenceSweeper`、SC-003 40 人測試 | FR-010 ~ FR-012；AC-003、AC-012 ~ AC-014、AC-018、AC-022、AC-026 |
| 6 Polish | `verify_diagrams.py` 圖表驗證、`ruff`／`mypy`、quickstart 手動驗證 | 憲章 VII、VIII |

## Complexity Tracking

憲章檢查沒有違規，也沒有例外。原本列在此處的 `-charset UTF-8` 與 ELK 版面引擎兩項，已由憲章 1.0.1
（原則 VIII）明文納入，不再是例外。
