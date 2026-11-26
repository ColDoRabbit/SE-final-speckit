# Implementation Plan: 子功能 004：匯出搶答結果

**Branch**: `004-export-buzz-results` | **Date**: 2026-11-26 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/004-export-buzz-results/spec.md`

## Summary

搶答結束後，老師可在管理頁面先確認，再把每題搶答成功的答案寫回 002 匯入時保存的 Google 試算表位置；
未搶答題目不送出寫入，重複匯出覆寫同一位置。老師也可下載每題一列的 UTF-8 CSV。學生、搶答尚未結束、
資料無法完整對應或 Google 沒有當下編輯權限時，都由伺服器拒絕。

技術做法：

- **沿用 001～003**：FastAPI、原生 JavaScript、記憶體 repository、`TeacherSession`／`RoleGuard`、
  `DomainError`、`QuestionSet`、`BuzzBoard.results()` 與 `GuidedNotesGateway.write_cells()`，不新增套件。
- **先驗證、後寫入**：`ResultExportService` 以 `(question_number, blank_label)` 完成全部唯一對應後，才建立
  `CellWrite` 並呼叫 gateway；未搶答題目不產生 `CellWrite`（research R-31）。
- **以實際寫入判斷權限**：不得用匯入時的 `QuestionSet.writable` 提前阻擋；每次都呼叫 Google，403 轉成含
  服務帳戶與「編輯者」指示的 `SHEET_WRITE_DENIED`（research R-32）。
- **標準 CSV**：標準函式庫 `csv` 負責逗號、雙引號與換行，回應使用 UTF-8 BOM，題組依填空標籤組合在同一欄
  （research R-33）。
- **受保護的檔案下載**：CSV 以帶 Bearer token 的 `fetch` 取得 blob 再觸發下載，不用無法帶 token 的普通連結
  （research R-34）。

## Technical Context

**Language/Version**: Python 3.11+（本機 3.13）；前端為瀏覽器原生 JavaScript（ES modules）

**Primary Dependencies**: 沿用 001～003（`fastapi`、`uvicorn[standard]`、`pydantic-settings`、`google-auth`、
`requests`；開發 `pytest`、`httpx`、`ruff`、`mypy`、`types-requests`）。CSV 使用 Python 標準函式庫；**不新增套件**。

**Storage**: 伺服器記憶體中的 `ActivityRepository`、`QuestionRepository`、`BuzzRepository`；寫回目標是原 Google
試算表；CSV 只在記憶體產生，不保存到伺服器檔案

**Testing**: `python -m pytest`（包含 pytest 單元／整合／契約、Node 前端測試與圖表一致性測試）；Google 寫入以
`FakeGuidedNotesGateway` 驗證，不在自動測試使用真實憑證

**Target Platform**: 本機伺服器 127.0.0.1；新版 Chromium／Firefox；老師在 Windows 11 或 macOS 瀏覽器操作

**Project Type**: Web 應用（沿用單一 Python 套件與同一份 static 前端）

**Performance Goals**: 最多 50 題時，Google 正常回應下 10 秒內完成或回報錯誤（SC-001）；CSV 在 2 秒內開始下載
（SC-005）

**Constraints**:

- 只使用 002 匯入時保存的 `SheetSource` 與 `Blank.cell`；不重新讀取或重新定位、不寫死儲存格。
- 對應驗證未全部通過前不得呼叫 gateway；沒有 winner 的題目不得產生寫入。
- 每次匯出都實際嘗試寫入，不依賴可能過期的 `QuestionSet.writable`。
- 所有受保護端點每次都驗證老師身分與活動階段；CSV 不可經公開靜態網址取得。
- 日誌、錯誤與回應不得包含金鑰、token、內部堆疊或完整 Google 回應內容。

**Scale/Scope**: 每場 2～20 組、50 題以內；新增 2 個 HTTP 端點、3 個服務／領域模組、1 個前端面板；
不新增資料庫、背景工作或 WebSocket 事件

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| 原則 | 本計畫的做法 | Phase 0 前 | Phase 1 後 |
|------|--------------|:---:|:---:|
| I. 品質與錯誤處理 | 新增 `EXPORT_DATA_MISMATCH`、`SHEET_WRITE_DENIED`、`SHEET_WRITE_UNAVAILABLE`；訊息均為繁體中文並提供修正方式；前端顯示統一 error；寫回成功才顯示摘要 | ✅ | ✅ |
| II. 機敏資料 | 沿用環境變數與 repo 外金鑰；CSV 與摘要不含 token、服務帳戶金鑰、暱稱或內部位置；log 只記例外類型／HTTP 狀態 | ✅ | ✅ |
| III. 測試標準 | 每條 AC 至少一個 `004_ac_###` 測試；Fake gateway 驗證呼叫次數與 writes；每個 Phase 跑完整 `python -m pytest` | ✅ | ✅ |
| IV. 伺服器為唯一權威 | `TeacherSession` 每次驗證角色；服務每次檢查最新活動為已結束且曾開始；前端隱藏按鈕不是授權依據 | ✅ | ✅ |
| V. 不硬編碼位置 | 只使用 `QuestionSet.source` 與 `Blank.cell`；以題號與 label 完整唯一對應，不重新掃描試算表或寫死 A1 位置 | ✅ | ✅ |
| VI. 可追溯性 | spec 的 FR／AC、research、contracts、測試檔與後續 tasks 都保留編號對應 | ✅ | ✅ |
| VII. 程式碼風格 | Python snake_case、完整型別與 mypy strict；JS camelCase；文件與畫面繁體中文、識別字英文 | ✅ | ✅ |
| VIII. PlantUML 設計優先 | 以 `diagrams/004-*.puml` 為藍圖；規劃新增的第三個寫入錯誤碼先更新類別圖並重生 PNG；Polish 階段啟用 004 雙向驗證 | ✅ | ✅ |

**結果**：Phase 0 與 Phase 1 後皆全部通過，沒有違規或例外。

## 設計藍圖（憲章原則 VIII）

### 本次規劃對圖表的調整

| 圖表 | 調整內容 | 原因 |
|------|----------|------|
| 類別圖 | `ErrorCode` 加入 `SHEET_WRITE_UNAVAILABLE` | R-32：寫入網路／Google 暫時故障不能沿用「無法讀取」訊息 |
| HTTP 契約 | 端點定為 `POST /api/teacher/buzz/results/export` 與 `GET /api/teacher/buzz/results.csv` | R-34：與既有 buzz 老師端點同一命名空間，且 CSV 是結果資源 |
| 寫回時序圖 | 成功前先完成所有題號、標籤與位置唯一性驗證；Google 暫時失敗另回寫入錯誤 | R-31、R-32 |

### 圖表與程式對應

| 圖表元素 | 程式位置 |
|----------|----------|
| ResultExportPanel | `src/quiz_app/static/js/result_export_panel.js` |
| TeacherConsoleView／ViewState／ApiClient | `src/quiz_app/static/js/teacher_console_view.js`、`view_state.js`、`api_client.js` |
| ResultExportController | `src/quiz_app/api/result_export_controller.py`（FastAPI `APIRouter`） |
| ResultExportService／ExportContext | `src/quiz_app/services/result_export_service.py` |
| ResultCsvBuilder | `src/quiz_app/services/result_csv_builder.py` |
| ExportSummary／CsvDocument | `src/quiz_app/domain/exports.py` |
| QuestionSet／Question／Blank／CellWrite／SheetSource | `src/quiz_app/domain/questions.py`（002，沿用） |
| QuestionResult／Submission／BlankAnswer／BuzzBoard | `src/quiz_app/domain/buzz.py`（003，沿用） |
| GuidedNotesGateway／GoogleSheetsGateway | `src/quiz_app/integrations/guided_notes_gateway.py`、`google_sheets_gateway.py` |
| ActivityRepository／QuestionRepository／BuzzRepository | `src/quiz_app/repositories/` 既有 repository |
| ErrorCode／DomainError／ValidationError | `src/quiz_app/domain/errors.py` |
| AppContainer | `src/quiz_app/main.py`（組裝新服務與 router） |

## Project Structure

### Documentation (this feature)

```text
specs/004-export-buzz-results/
├── spec.md
├── plan.md              # 本文件
├── research.md          # Phase 0：R-31 ~ R-36
├── data-model.md        # Phase 1
├── quickstart.md        # Phase 1
├── contracts/
│   └── http-api.md      # 2 個老師端點、檢查順序、3 個新錯誤碼
├── checklists/
│   └── requirements.md
└── tasks.md             # Phase 2（/speckit-tasks 產生）

diagrams/
├── 004-component.puml / .png
├── 004-class.puml / .png
├── 004-sequence-export-sheet.puml / .png
└── 004-sequence-download-csv.puml / .png
```

### Source Code (repository root)

只列新增（＋）與修改（～）的檔案：

```text
～ scripts/verify_diagrams.py            # Polish：ACTIVE_FEATURES 加入 "004"

src/quiz_app/
～ main.py                               # 組裝服務、掛載 router
├── domain/
│   ＋ exports.py                        # ExportSummary、CsvDocument
│   ～ errors.py                         # 3 個 004 錯誤碼
├── services/
│   ＋ result_export_service.py          # ExportContext、完整對應、寫回
│   ＋ result_csv_builder.py             # CSV 每題一列與 UTF-8 內容
├── integrations/
│   ～ guided_notes_gateway.py           # 明確寫入錯誤契約
│   ～ google_sheets_gateway.py          # 403／暫時故障分成寫入錯誤
├── api/
│   ＋ result_export_controller.py        # POST 寫回、GET CSV
│   ～ schemas.py                         # ExportSummaryView／Response
└── static/
    ～ teacher.html、css/app.css
    └── js/
        ＋ result_export_panel.js
        ～ teacher_console_view.js、view_state.js、api_client.js

tests/
├── support/
│   ～ fake_guided_notes_gateway.py       # 可模擬 write error、保留 writes
│   ＋ export_helpers.py                  # 建立已結束活動、題目與結果
├── unit/
│   ＋ test_004_result_export_service.py
│   ＋ test_004_result_csv_builder.py
│   ＋ test_004_error_codes.py
│   ～ test_002_google_sheets_gateway.py  # 寫入錯誤分流
├── integration/
│   ＋ test_004_us1_sheet_export.py
│   ＋ test_004_us2_access_and_errors.py
│   ＋ test_004_us3_csv.py
│   ＋ test_004_performance.py
├── contract/
│   ＋ test_004_result_export_contract.py
└── frontend/
    ～ view_state.test.mjs
    ＋ result_export_panel.test.mjs
```

**Structure Decision**：沿用單一 FastAPI 套件與分層。外部寫入與對應規則集中在 `ResultExportService`；CSV 格式集中
在純 `ResultCsvBuilder`；controller 只處理 HTTP schema／headers；前端面板只負責確認、送出與顯示結果。

## 實作階段與測試關卡（供 /speckit-tasks 參考）

每個 Phase 結束執行 `python -m pytest`；全部通過才進入下一階段。

| Phase | 內容 | 對應 |
|-------|------|------|
| 1 Setup | export 測試 helper、Fake gateway 寫入失敗模式及其回歸測試 | Setup；憲章 III |
| 2 Foundation | 004 錯誤碼、`ExportSummary`、`CsvDocument`、`ExportContext`、`ResultExportService.export_context` 與完整對應驗證 | FR-001、FR-003～FR-005、FR-008、FR-009；AC-003、AC-005、AC-010 |
| 3 US-01（P1） | Google 寫入錯誤分流、`export_to_sheet`、POST 端點、確認框、成功摘要與重複寫回 | FR-001～FR-008；AC-001～AC-003、AC-008、AC-009、AC-011 |
| 4 US-02（P1） | 學生／階段／權限契約與 UI 錯誤；確認無寫入副作用 | FR-001、FR-007～FR-009；AC-004～AC-006、AC-010、AC-011 |
| 5 US-03（P2） | `ResultCsvBuilder`、CSV endpoint、授權 blob 下載與格式測試 | FR-009～FR-012；AC-006、AC-007 |
| 6 Polish | 50 題效能、3 次重複寫回、秘密掃描、ruff／mypy、004 圖表啟用、quickstart 手動驗證與 README | SC-001～SC-006；憲章 II、VII、VIII |

## Complexity Tracking

憲章檢查沒有違規，也沒有例外。
