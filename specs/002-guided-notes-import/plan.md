# Implementation Plan: 子功能 002：匯入 Guided Notes

**Branch**: `002-guided-notes-import` | **Date**: 2026-11-24 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/002-guided-notes-import/spec.md`

## Summary

老師在「準備中」的活動貼上 Google 試算表網址，系統以服務帳戶直接讀取網址所指的工作表，依「題號」
「題目」「作答」標題列與題號動態找出每一題（單題／題組、子填空數）與每個填空的作答位置，整份取代
目前活動的題目清單；老師可查看題目清單，學生取不到任何題目資訊。

技術做法：

- **延續 001**：FastAPI、記憶體儲存、`sessionStorage` token、`RoleGuard`、`DomainError` 錯誤格式、
  `python -m pytest` 單一測試指令，不另起爐灶。本子功能不新增 WebSocket 事件。
- **Google 存取**：`google-auth` 的服務帳戶憑證＋`AuthorizedSession` 直接呼叫 Sheets／Drive REST API，
  取得顯示文字、合併儲存格、工作表總欄數與編輯權限（research R-12、R-13）。
- **介面隔離**：001 預留的 `integrations/` 套件中以 `GuidedNotesGateway` 介面隔離 Google；測試使用
  假的 gateway 與模擬試算表，不連線、不用真實憑證。介面預留 `write_cells` 給匯出子功能（R-14）。
- **純函式解析**：`GuidedNotesParser` 只依賴 domain 物件，不碰 Google API（R-15）。
- **圖表驗證**：`verify_diagrams.py` 擴充為同時比對 001 與 002 的圖表（R-20）。

## Technical Context

**Language/Version**: Python 3.11+（本機為 3.14）；前端為瀏覽器原生 JavaScript（ES modules）

**Primary Dependencies**:

- 沿用 001：`fastapi`、`uvicorn[standard]`、`pydantic-settings`；開發 `pytest`、`httpx`、`ruff`、`mypy`
- 新增執行期：`google-auth>=2.30`（服務帳戶憑證、權杖更新）、`requests>=2.32`（`AuthorizedSession`
  的傳輸層）
- 新增開發：`types-requests>=2.32`（`mypy --strict`）；`google-auth` 若缺少型別資訊，於 `pyproject.toml` 以
  `[[tool.mypy.overrides]]` 對 `google.*` 設定 `ignore_missing_imports`，不放寬專案自身的檢查

**Storage**: 伺服器記憶體（`QuestionRepository`，以 `activity_id` 為鍵）；重新啟動即清空

**Testing**:

- `python -m pytest`（單一指令，含 001 全部測試、002 單元／整合／契約測試、`node --test` 前端測試、
  圖表一致性測試）
- 所有 Google 相關測試使用 `FakeGuidedNotesGateway`；`GoogleSheetsGateway` 以模擬的 HTTP session
  做單元測試（驗證請求網址、GridRange 轉換、錯誤對應），不連線、不讀真實憑證
- 圖表一致性：`python scripts/verify_diagrams.py`

**Target Platform**: Windows 11 本機（亦可在 macOS／Linux 執行）；新版 Chromium／Firefox；需要連線到
`sheets.googleapis.com`、`www.googleapis.com`、`oauth2.googleapis.com`（只在匯入時）

**Project Type**: Web 應用（沿用 001 的單一 Python 套件）

**Performance Goals**: 50 題以內的學習單從按下匯入到顯示清單 ≤ 10 秒（SC-001）：每次匯入 3 個 Google
請求共用 10 秒總時限（research R-12）；解析 50 題 < 50 毫秒（以假 gateway 測試）

**Constraints**:

- 只監聽 127.0.0.1；uvicorn 單一 worker（沿用 001）。
- 服務帳戶憑證檔放在專案外，路徑只來自 `.env` 的 `GOOGLE_SERVICE_ACCOUNT_FILE`；憑證內容與權杖不得
  出現在 log、錯誤訊息、回應、圖表與 commit。
- 不寫死任何儲存格位址、列號或欄號（憲章原則 V）。
- 所有使用者看到的訊息為繁體中文。

**Scale/Scope**: 每份學習單約 5～50 題、數百列；1 位老師；新增 2 個 HTTP 端點、1 個前端面板

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| 原則 | 本計畫的做法 | Phase 0 前 | Phase 1 後 |
|------|--------------|:---:|:---:|
| I. 品質與錯誤處理 | 網址、Google 回應、試算表內容都先驗證；13 個新錯誤碼各有固定的繁體中文訊息，`details` 說明修正方式（缺少的標題、重複題號、分享對象）；Google 例外一律轉為 `DomainError`，不吞例外、不回傳部分結果（R-15、R-17、contracts） | ✅ | ✅ |
| II. 機敏資料 | 憑證檔路徑只從 `.env`（`GOOGLE_SERVICE_ACCOUNT_FILE`）讀取，憑證檔放專案外；`.env.example` 只放明顯的假路徑；`.gitignore` 加上憑證檔名防呆；啟動時缺少憑證設定會在 log 顯示繁體中文警告，匯入時回 `GOOGLE_NOT_CONFIGURED` 並停用匯入，不以預設值替代；log 與錯誤只出現服務帳戶 email（R-13） | ✅ | ✅ |
| III. 測試標準 | 每條 AC 至少一個測試，名稱含 `002_ac_###`；解析器以模擬 `SheetGrid` 測正常與邊界案例；假 gateway 讓測試不連線、不用真實憑證；單一指令 `python -m pytest`；每個 Phase 回報結果（R-14、R-20） | ✅ | ✅ |
| IV. 伺服器為唯一權威 | 角色由 `teacher_session` 每次請求檢查；活動狀態由伺服器判定並在讀取後重新確認（AC-023）；`imported_at` 用伺服器 `Clock`；學生 token 對兩個端點都回 403（AC-007、AC-014）；不新增推播給學生 | ✅ | ✅ |
| V. 不硬編碼位置 | 標題列依文字定位、題目起點依題號、範圍依下一個起點列、作答位置依標題欄與合併儲存格推導（R-15）；找不到標題時指出缺少的標題；AC-003（平移）與 AC-009（欄位順序調換、插入欄與空白列）即原則 V 要求的測試 | ✅ | ✅ |
| VI. 可追溯性 | spec 的 FR／AC 已編號（FR-017、AC-022 已移除且不重複使用）；contracts 的檢查順序表標註 AC；測試名稱含 AC 編號；tasks 將標註 FR／AC | ✅ | ✅ |
| VII. 程式碼風格 | 沿用 001：snake_case＋型別標註＋`mypy --strict`；JS camelCase（JS 型別標註豁免同 001）；文件繁體中文、識別字英文；解析步驟拆成單一職責的私有方法 | ✅ | ✅ |
| VIII. PlantUML 設計優先 | 以 `diagrams/002-*.puml` 為藍圖，模組對應見下方表格；規劃造成的調整已先更新 `.puml` 並重新產生 PNG（全部 < 4096 px）；`verify_diagrams.py` 擴充為同時驗證 001 與 002（R-20） | ✅ | ✅ |

**結果**：全部通過，沒有違規或例外。

## 設計藍圖（憲章原則 VIII）

### 本次規劃對圖表的調整

技術選型確定後，以下調整已同步到 `.puml` 並重新產生 PNG：

| 圖表 | 調整內容 | 原因 |
|------|----------|------|
| 組件圖、類別圖、匯入時序圖 | `SpreadsheetGateway` 改名為 `GuidedNotesGateway` | 使用者指定，與 001 R-11 預留的名稱一致 |
| 類別圖 | `GuidedNotesGateway` 新增 `write_cells(source, writes)`，新增 `CellWrite` | 預留給匯出子功能（使用者指定） |
| 類別圖 | `Settings.google_credentials_file` 改為 `google_service_account_file` | 對應 `.env` 的 `GOOGLE_SERVICE_ACCOUNT_FILE`（使用者指定） |
| 類別圖 | `SheetSource` 新增 `spreadsheet_title`；`QuestionSet` 新增 `service_account_email` | 清單顯示試算表名稱；查看清單時不必再讀憑證（data-model） |
| 類別圖、匯入時序圖 | `ErrorCode` 新增 `ACTIVITY_CHANGED`；讀取後活動改變改回此錯誤碼 | 與「活動已開始」訊息區分（R-17） |
| 匯入時序圖 | HTTP 狀態定案：試算表找不到／沒權限／工作表不存在／格式錯誤為 422、未設定憑證 503、無法連線 502、活動狀態 409 | contracts；老師可修正的問題不用 403，避免與角色錯誤混淆（R-17） |
| 組件圖 | 新增 `ViewState <<001 擴充>>`（`questionPanelState`），`QuestionImportPanel` 依賴它 | 顯示邏輯放純函式，以 `node --test` 測試（R-19） |
| 組件圖 | `GoogleSheetsGateway` 標示以 `google-auth` 呼叫 Sheets／Drive REST API；`Settings` 標示 `GOOGLE_SERVICE_ACCOUNT_FILE`；`LocalConfig` 改為「.env 與專案外的服務帳戶金鑰檔」 | R-12、R-13 |

### 圖表與程式對應

| 圖表元素 | 程式位置 |
|----------|----------|
| QuestionImportPanel | `src/quiz_app/static/js/question_import_panel.js` |
| QuestionController | `src/quiz_app/api/question_controller.py`（FastAPI `APIRouter`） |
| QuestionImportService／GuidedNotesParser | `src/quiz_app/services/*.py`（檔名為 snake_case 的類別名稱） |
| QuestionRepository | `src/quiz_app/repositories/question_repository.py` |
| GuidedNotesGateway／GoogleSheetsGateway | `src/quiz_app/integrations/guided_notes_gateway.py`、`google_sheets_gateway.py` |
| QuestionKind／SheetUrl／SheetSource／SheetGrid／CellRange／WorksheetSnapshot／HeaderLocation／CellPosition／Blank／Question／QuestionSet／CellWrite | `src/quiz_app/domain/questions.py` |

001 既有的元素（標示 `<<001>>`、`<<001 擴充>>`）沿用 [001 plan](../001-user-roles-groups/plan.md) 的
對應表（`verify_diagrams.py` 會合併兩份 plan 的對應表，R-20）。

### 001 元素的擴充

| 001 元素 | 擴充內容 |
|----------|----------|
| `ErrorCode`（`domain/errors.py`） | 新增 13 個錯誤碼與訊息（contracts 錯誤碼表） |
| `Settings`（`infra/settings.py`） | 新增 `google_service_account_file: Path \| None` |
| `TeacherConsoleView`（`static/js/teacher_console_view.js`、`static/teacher.html`） | 掛上 `QuestionImportPanel`；活動狀態改變時更新面板 |
| `ViewState`（`static/js/view_state.js`） | 新增純函式 `questionPanelState`（R-19） |
| `AppContainer`／`create_app`（`main.py`） | 新增 `question_repository`、`guided_notes_gateway`、`guided_notes_parser`、`question_import_service`；`create_app` 可注入 gateway（R-14） |
| `LocalConfig`（`.env.example`） | 新增 `GOOGLE_SERVICE_ACCOUNT_FILE` |

## Project Structure

### Documentation (this feature)

```text
specs/002-guided-notes-import/
├── spec.md
├── plan.md              # 本文件
├── research.md          # Phase 0：設計決策 R-12 ~ R-20（接續 001 的 R-01 ~ R-11）
├── data-model.md        # Phase 1：實體、驗證規則、狀態
├── quickstart.md        # Phase 1：服務帳戶設定、測試、手動驗證情境
├── contracts/
│   └── http-api.md      # Phase 1：2 個端點、檢查順序、錯誤碼
├── checklists/
│   └── requirements.md
└── tasks.md             # Phase 2（/speckit-tasks 產生，本指令不建立）

diagrams/
├── 002-component.puml / .png
├── 002-class.puml / .png
├── 002-sequence-import-questions.puml / .png
└── 002-sequence-parse-guided-notes.puml / .png
```

### Source Code (repository root)

只列出新增（＋）與修改（～）的檔案，其餘沿用 001：

```text
～ pyproject.toml                      # 新增 google-auth、requests；dev 新增 types-requests>=2.32；mypy overrides
～ .env.example                        # GOOGLE_SERVICE_ACCOUNT_FILE=（明顯的假路徑，指向專案外）
～ .gitignore                          # *service-account*.json、credentials*.json
～ scripts/verify_diagrams.py          # 多份圖表與 plan、去除 <<…>>、檢查 integrations/（R-20）

src/quiz_app/
～ main.py                             # 組裝 002 的服務；create_app(..., guided_notes_gateway=None)
├── domain/
│   ～ errors.py                       # ErrorCode 新增 13 個成員與訊息
│   ＋ questions.py                    # QuestionKind, SheetUrl, SheetSource, CellRange, SheetGrid,
│                                      # WorksheetSnapshot, HeaderLocation, CellPosition, Blank,
│                                      # Question, QuestionSet, CellWrite
├── services/
│   ＋ guided_notes_parser.py          # 純函式解析（R-15）
│   ＋ question_import_service.py      # 匯入流程（R-18）
├── repositories/
│   ＋ question_repository.py
├── integrations/
│   ～ __init__.py                     # 更新說明
│   ＋ guided_notes_gateway.py         # GuidedNotesGateway（Protocol）
│   ＋ google_sheets_gateway.py        # google-auth＋Sheets／Drive REST（R-12）
├── infra/
│   ～ settings.py                     # google_service_account_file
├── api/
│   ～ schemas.py                      # ImportQuestionsRequest
│   ＋ question_controller.py          # POST /api/teacher/questions/import、GET /api/teacher/questions
└── static/
    ～ teacher.html                    # 題目區塊
    ～ css/app.css
    └── js/
        ＋ question_import_panel.js
        ～ teacher_console_view.js
        ～ view_state.js               # questionPanelState

tests/
├── support/
│   ＋ fake_guided_notes_gateway.py    # FakeGuidedNotesGateway（R-14）
│   ＋ guided_notes_builder.py         # 產生範本與變形學習單的 SheetGrid
├── ～ conftest.py                     # 注入假 gateway 的 app／client 夾具
├── unit/
│   ＋ test_002_settings.py            # google_service_account_file
│   ＋ test_002_error_codes.py         # 13 個錯誤碼的狀態與訊息
│   ＋ test_002_question_repository.py
│   ＋ test_002_sheet_url.py
│   ＋ test_002_guided_notes_parser.py # FR-008 ~ FR-013、AC-003、AC-009、AC-020、AC-021、AC-027、AC-028
│   ＋ test_002_question_models.py     # missing_numbers、to_summary、to_a1、CellRange
│   ＋ test_002_question_import_service.py
│   ＋ test_002_google_sheets_gateway.py  # 模擬 HTTP session：請求、GridRange 轉換、錯誤對應、write_cells
│   ＋ test_002_fake_gateway.py        # 假 gateway 的工作表選擇與 write_cells 記錄
│   ＋ test_002_sc_002_variants.py     # SC-002、SC-003：範本＋4 份變形
│   ～ test_verify_diagrams.py         # 多份圖表、<<…>> 去除
├── integration/
│   ＋ test_002_us1_import.py
│   ＋ test_002_us2_question_list.py
│   ＋ test_002_us3_blank_positions.py
│   ＋ test_002_no_secrets_in_logs.py  # 憑證內容不出現在 log 與回應
│   ＋ test_002_sc_001_performance.py  # SC-001：50 題
│   ＋ test_002_sc_005_student_access.py  # SC-005：學生存取一律拒絕
├── contract/
│   ＋ test_002_question_contract.py
└── frontend/
    ～ view_state.test.mjs             # questionPanelState
```

**Structure Decision**：沿用 001 的單一 Python 套件與分層（api／services／repositories／domain／
infra），Google 相關程式只出現在 `integrations/google_sheets_gateway.py`；其他層只依賴
`GuidedNotesGateway` 介面與 domain 物件。測試輔助放在 `tests/support/`，不進 `src/`，因此不受類別圖
比對。

## 實作階段與測試關卡（供 /speckit-tasks 參考）

依憲章原則 III，每個 Phase 結束時執行 `python -m pytest` 並回報結果，全部通過才進入下一個 Phase。

| Phase | 內容 | 對應 |
|-------|------|------|
| 1 Setup | 相依套件、`.env.example`、`.gitignore`、`Settings` 欄位；`verify_diagrams.py` 多圖表擴充（先讓 001 測試照常通過）；`tests/support/` 的假 gateway 與學習單產生器 | 憲章 II、III、VIII |
| 2 Foundation | `domain/questions.py`、`ErrorCode` 擴充、`QuestionRepository`、`GuidedNotesGateway` 介面、`AppContainer`／`create_app` 組裝與注入 | FR-014 ~ FR-016 |
| 3 US-01（P1） | `SheetUrl`、`GuidedNotesParser`、`QuestionImportService`、POST 匯入端點、`GoogleSheetsGateway`（讀取）、匯入面板 | FR-001 ~ FR-014、FR-016；AC-001 ~ AC-011、AC-015 ~ AC-018、AC-020、AC-021、AC-023、AC-027 ~ AC-031 |
| 4 US-02（P2） | GET 清單端點、清單呈現（題型、替代位置標示、缺少題號、編輯權限提醒）、`questionPanelState` | FR-003、FR-018、FR-019；AC-014、AC-019、AC-024（清單標示）、AC-028（提醒） |
| 5 US-03（P3） | 作答位置驗證（單題、題組、合併、最後一欄）；`write_cells` 預留方法與單元測試 | FR-011、FR-015；AC-012、AC-013、AC-024 ~ AC-026 |
| 6 Polish | `verify_diagrams.py`、`ruff`／`mypy`、SC-001／SC-002 測試、quickstart 手動驗證 | 憲章 VII、VIII；SC-001 ~ SC-005 |

## Complexity Tracking

憲章檢查沒有違規，也沒有例外。
