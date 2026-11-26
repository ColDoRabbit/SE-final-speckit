# Tasks: 子功能 004 匯出搶答結果

**Input**: Design documents from `/specs/004-export-buzz-results/`

**Prerequisites**: [plan.md](./plan.md)、[spec.md](./spec.md)、[research.md](./research.md)、
[data-model.md](./data-model.md)、[contracts/http-api.md](./contracts/http-api.md)

**Tests**: spec 的每條 AC 都要求可獨立驗證，且憲章原則 III 要求每個 Phase 跑完整測試；以下採「同一 Phase 內先紅後綠」的測試先行。所有驗收測試函式名稱 MUST 含對應的 `test_004_ac_###`，且每個 Phase checkpoint 的完整測試 MUST 全數通過才可進入下一 Phase。

**Organization**: 先建立共用模型與完整對應基礎，再依 US-01、US-02、US-03 完成可獨立驗收的增量。

## Format: `[ID] [P?] [Story] Description`

- **[P]**：不同檔案且不依賴尚未完成的 task，可平行處理
- **[Story]**：對應 spec 的 user story
- 每項均列出精確檔案路徑、FR／AC 或明確約束

---

## Phase 1: Setup（共用測試基礎）

**Purpose**：建立 004 測試資料與可觀察的假 Google 寫入，先不修改正式匯出流程。

- [X] T001 在 `tests/support/fake_guided_notes_gateway.py` 新增 `write_fail_with`、`write_count` 與「失敗時不得加入 writes」行為，並在 `tests/unit/test_002_fake_gateway.py` 加回歸測試（Setup；支援 FR-005、FR-007、FR-008）
- [X] T002 [P] 在 `tests/support/export_helpers.py` 建立可重用的老師 session、已結束／進行中活動、QuestionSet、BuzzBoard winner 與單題／題組／未搶答測試資料工廠（Setup；支援 FR-001、FR-003～FR-005、FR-010～FR-012）
- [X] T003 [P] 在 `tests/unit/test_004_export_helpers.py` 加 helper 自我檢查，確認工廠產生相同 activity id、已記錄位置與完整 label（Setup；支援 FR-003、FR-004）
- [X] T004 執行 `python -m pytest`，在 `specs/004-export-buzz-results/tasks.md` 的 Phase 1 checkpoint 記錄通過／失敗數；有任何失敗 MUST 先修正，不得進入 Phase 2（Setup；憲章 III）

**Checkpoint**：測試 fixture 可建立完整 004 情境，Fake gateway 可證明「有沒有真正嘗試寫入」。

**Phase 1 結果（2026-11-26）**：`python -m pytest` → 612 passed、0 failed、1 warning（10.24 秒）；可進入 Phase 2。

---

## Phase 2: Foundational（所有故事的阻擋前置）

**Purpose**：建立共用輸出模型、活動／題目／結果完整性檢查與應用組裝。

**⚠️ CRITICAL**：此階段完成前不可開始任何 user story endpoint 或 UI。

- [X] T005 [P] 在 `tests/unit/test_004_error_codes.py` 先寫 3 個錯誤碼契約測試；在 `tests/unit/test_004_result_export_service.py` 先寫 `export_context` 與 `build_writes` 失敗測試：題號、題型、blank label、answer label、winner activity/question、重複 cell 任一不一致皆為 `EXPORT_DATA_MISMATCH`，且 gateway 呼叫數為 0（FR-003～FR-005、FR-008、FR-009；AC-010）
- [X] T006 [P] 在 `src/quiz_app/domain/exports.py` 建立 frozen `ExportSummary` 與 `CsvDocument`：summary 僅含 `activity_id`、兩個目標名稱、非負題數／儲存格數；CSV filename 為 `buzz-results-{六位數 join_code}.csv`、content 為不含 BOM 的 Unicode 文字（FR-008、FR-010、FR-012）
- [X] T007 在 `src/quiz_app/domain/errors.py` 新增 `EXPORT_DATA_MISMATCH`、`SHEET_WRITE_DENIED`、`SHEET_WRITE_UNAVAILABLE` 與 `_ERROR_SPECS`，同步更新模組註解中的錯誤碼數量（FR-007、FR-008；AC-004、AC-010）
- [X] T008 在 `src/quiz_app/services/result_export_service.py` 建立 frozen `ExportContext` 與同步 `export_context(session)`：再次檢查 `session.role is TEACHER`、最新活動存在且 `status == ENDED and started_at is not None`、三個 repository 使用相同 activity id（FR-001、FR-009）
- [X] T009 在 `src/quiz_app/services/result_export_service.py` 實作純 `_build_writes(question_set, results)`：完整驗證後依 `Question.blanks` 順序回傳 `CellWrite`；winner 為空不產生 write；不得讀取 `QuestionSet.writable`（FR-003～FR-005、FR-007；R-31）
- [X] T010 在 `src/quiz_app/main.py` 的 `AppContainer`／`build_container` 組裝 `ResultExportService`，沿用同一組 Activity／Question／Buzz repositories 與 GuidedNotesGateway（FR-001、FR-003、FR-009）
- [X] T011 執行 `python -m pytest`，在 `specs/004-export-buzz-results/tasks.md` 的 Phase 2 checkpoint 記錄完整通過數，確認 001～003 無回歸；有任何失敗不得進入 US1（Setup；憲章 III）

**Checkpoint**：任何 user story 都能取得同一份、已驗證且不含錯配的 `ExportContext`；錯配時尚未發生外部副作用。

**Phase 2 結果（2026-11-26）**：`python -m pytest` → 626 passed、0 failed、1 warning（10.34 秒）；`ruff check src tests scripts` 與 `mypy` 均通過，可進入 US1。

---

## Phase 3: User Story 1 — 老師把答案寫回 Guided Notes（Priority: P1）🎯 MVP

**Goal**：結束搶答後，老師確認才把單題／題組答案寫回匯入時位置；未搶答不寫，重複匯出覆寫同位置並顯示摘要。

**Independent Test**：以 Fake gateway 完成一場含單題、兩格題組與未搶答題的活動；取消時 0 次 request，確認後 writes
精確等於 3 格，未搶答位置不存在於 writes；連續匯出 3 次內容相同（AC-001～AC-003、AC-008、AC-009）。

### Tests for User Story 1

- [X] T012 [P] [US1] 在 `tests/integration/test_004_us1_sheet_export.py` 先寫名稱含 `test_004_ac_001`～`003`、`009` 的測試：使用匯入前已插入額外列且答案欄移到 AB 欄的資料，驗證 POST 成功摘要、單題／題組精確已記錄位置、未搶答與其他 cell 不變、3 次重複寫回相同 writes（FR-003～FR-006；AC-001～AC-003、AC-009；SC-002、SC-004）
- [X] T013 [P] [US1] 在 `tests/contract/test_004_result_export_contract.py` 先寫 POST `/api/teacher/buzz/results/export` 的無 body、200 `{summary}` snake_case schema 與不得包含 URL／spreadsheet id／cell／答案契約（FR-008、FR-009；AC-001）
- [X] T014 [P] [US1] 在 `tests/frontend/result_export_panel.test.mjs` 先寫 AC-008：`window.confirm` 取消時 request 呼叫數為 0；確認文字同時包含「修改原試算表」「覆寫相同位置」「版面改動後重新建立活動並匯入」

### Implementation for User Story 1

- [X] T015 [US1] 在 `src/quiz_app/services/result_export_service.py` 實作 async `export_to_sheet(session)`：先建立完整 writes，再最多一次 await gateway；空 writes 不呼叫 gateway；成功回 `ExportSummary`（FR-004～FR-006、FR-008）
- [X] T016 [P] [US1] 在 `src/quiz_app/api/schemas.py` 新增 `ExportSummaryView` 與 `ExportSummaryResponse`，欄位精確符合 `contracts/http-api.md`（FR-008）
- [X] T017 [US1] 在 `src/quiz_app/api/result_export_controller.py` 實作受 `TeacherSession` 保護的 POST `/api/teacher/buzz/results/export`，只呼叫 service 並回 summary；在 `src/quiz_app/main.py` 掛載 router（FR-001、FR-008、FR-009）
- [X] T018 [P] [US1] 在 `src/quiz_app/static/js/view_state.js` 新增可測試的 `resultExportState(activity, busy)`，僅 `results_available === true` 顯示且 busy 時停用操作（FR-001、FR-002）
- [X] T019 [US1] 在 `src/quiz_app/static/js/result_export_panel.js` 實作確認、取消零 request、處理中防重複、成功題數／儲存格數／目標名稱與統一錯誤顯示（FR-002、FR-008）
- [X] T020 [US1] 在 `src/quiz_app/static/teacher.html` 新增匯出區塊，在 `src/quiz_app/static/js/teacher_console_view.js` 掛上 ResultExportPanel 並於匯出目標活動切換時同步狀態，在 `src/quiz_app/static/css/app.css` 沿用既有按鈕與 alert 樣式（FR-001、FR-002、FR-008；SC-006）
- [X] T021 [US1] 執行 `python -m pytest`，在 `specs/004-export-buzz-results/tasks.md` 的 US1 checkpoint 記錄完整通過數，並以 Fake gateway 獨立驗收 AC-001～AC-003、AC-008、AC-009

**Checkpoint**：US1 可單獨示範完整寫回，是本功能 MVP。

**US1 結果（2026-11-26）**：`python -m pytest` → 633 passed、0 failed、1 warning（10.94 秒）；`ruff check src tests scripts` 與 `mypy` 均通過。

---

## Phase 4: User Story 2 — 權限與階段受到保護（Priority: P1）

**Goal**：學生、尚未結束、資料錯配及沒有當下編輯權限的要求都被拒絕且零寫入；匯入後才授權可直接重試。

**Independent Test**：依序以學生 token、進行中活動、錯配資料、403 gateway 與 stale `writable=false`／可寫 gateway
呼叫端點；前四者不得留下 writes，最後一種直接成功（AC-004～AC-006、AC-010、AC-011）。

### Tests for User Story 2

- [X] T022 [P] [US2] 在 `tests/integration/test_004_us2_access_and_errors.py` 先寫 AC-004～AC-006、AC-010、AC-011：角色／階段／錯配／403 全部無副作用，`writable=false` 但實際可寫時成功（FR-001、FR-007～FR-009；SC-003）
- [X] T023 [P] [US2] 在 `tests/unit/test_002_google_sheets_gateway.py` 先寫 writing=True 的 403→`SHEET_WRITE_DENIED`、連線／逾時／5xx→`SHEET_WRITE_UNAVAILABLE`，並確認讀取仍使用 002 舊錯誤碼（FR-007、FR-008；AC-004）
- [X] T024 [P] [US2] 在 `tests/contract/test_004_result_export_contract.py` 加 401、403、409、422、502 統一 error schema 與學生回應不得含試算表／答案資料的契約測試（FR-001、FR-008、FR-009、FR-010；AC-004～AC-006、AC-010）

### Implementation for User Story 2

- [X] T025 [US2] 在 `src/quiz_app/integrations/google_sheets_gateway.py` 依 `writing=True` 將 403、網路／逾時與非預期狀態分流到寫入專用錯誤；只記 HTTP status／例外型別，不記 Google body 或憑證（FR-007、FR-008）
- [X] T026 [US2] 在 `src/quiz_app/integrations/guided_notes_gateway.py` 更新 `write_cells` 的 DomainError 契約註解；在 `tests/support/fake_guided_notes_gateway.py` 讓權限失敗 details 使用當下服務帳戶與「編輯者」指示（FR-007、FR-008；AC-004）
- [X] T027 [US2] 在 `src/quiz_app/services/result_export_service.py` 補齊每次請求的角色／階段／資料檢查順序與繁中 `ValidationError` details，確認程式碼沒有以 `question_set.writable` return（FR-001、FR-007、FR-009）
- [X] T028 [US2] 在 `src/quiz_app/static/js/result_export_panel.js` 顯示 server 的 permission／retry details，失敗後恢復按鈕且不得顯示舊成功摘要（FR-007、FR-008；AC-004、AC-011；SC-006）
- [X] T029 [US2] 執行 `python -m pytest`，在 `specs/004-export-buzz-results/tasks.md` 的 US2 checkpoint 記錄完整通過數，獨立驗收 AC-004～AC-006、AC-010、AC-011

**Checkpoint**：US1 寫回仍正常，所有負向路徑由伺服器權威拒絕且不誤報成功。

**US2 結果（2026-11-26）**：`.venv/bin/python -m pytest` → 644 passed、0 failed、1 warning（11.28 秒）；`ruff check src tests scripts` 與 `mypy` 均通過。

---

## Phase 5: User Story 3 — 老師下載結果 CSV（Priority: P2）

**Goal**：老師下載每題一列、可由一般試算表軟體正確解析的 UTF-8 CSV；學生與錯誤階段不得下載。

**Independent Test**：下載含單題、兩格題組、未搶答，以及答案含逗號、雙引號、換行的 CSV，用 Python `csv.reader`
重新解析；列數、三欄、順序、空白與原答案完全正確（AC-006、AC-007）。

### Tests for User Story 3

- [X] T030 [P] [US3] 在 `tests/unit/test_004_result_csv_builder.py` 先寫 header、QuestionSet 順序、單題、`（1）…；（2）…`、未搶答空欄，以及逗號／雙引號／換行經 `csv.reader` 可逆的測試（FR-011、FR-012）
- [X] T031 [P] [US3] 在 `tests/integration/test_004_us3_csv.py` 先寫 CSV endpoint 的 UTF-8 BOM、`text/csv; charset=utf-8`、attachment filename、`Cache-Control: no-store`、老師成功與學生／進行中拒絕（FR-009～FR-012；AC-006、AC-007）
- [X] T032 [P] [US3] 在 `tests/frontend/result_export_panel.test.mjs` 加帶 token download 成功／錯誤、busy 防重複與不把 token 放 query string 的測試（FR-009、FR-010；AC-006、AC-007）

### Implementation for User Story 3

- [X] T033 [US3] 在 `src/quiz_app/services/result_csv_builder.py` 以 `io.StringIO(newline="")`、`csv.writer(lineterminator="\r\n")` 實作 `ResultCsvBuilder.build(context)`，依 blanks 順序組合答案並回 `CsvDocument`（FR-010～FR-012；R-33）
- [X] T034 [US3] 在 `src/quiz_app/api/result_export_controller.py` 實作 GET `/api/teacher/buzz/results.csv`：沿用 `export_context`、以 `utf-8-sig` bytes 回應並設定契約指定 headers（FR-009～FR-012；AC-006、AC-007）
- [X] T035 [US3] 在 `src/quiz_app/static/js/api_client.js` 新增 `download(path)`：Bearer header、成功 blob 與 Content-Disposition filename、失敗 JSON error；token 不得進入 URL（FR-009、FR-010；AC-006、AC-007）
- [X] T036 [US3] 在 `src/quiz_app/static/js/result_export_panel.js` 接上下載按鈕與錯誤／busy 狀態，在 `src/quiz_app/static/js/teacher_console_view.js` 傳入 download dependency（FR-010；AC-007；SC-006）
- [X] T037 [US3] 執行 `python -m pytest`，在 `specs/004-export-buzz-results/tasks.md` 的 US3 checkpoint 記錄完整通過數，獨立驗收 AC-006、AC-007

**Checkpoint**：三個 user stories 都可獨立操作，CSV 下載不依賴 Google 編輯權限。

**US3 結果（2026-11-26）**：`.venv/bin/python -m pytest` → 650 passed、0 failed、1 warning（11.38 秒）；`ruff check src tests scripts` 與 `mypy` 均通過。

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**：效能、安全、圖表、文件與真實流程最終驗證。

- [X] T038 [P] 在 `tests/integration/test_004_performance.py` 加最多 50 題的 mapping／CSV < 2 秒與 Fake gateway 寫回 < 10 秒測試，並驗證 3 次重複寫回沒有額外位置（SC-001、SC-004、SC-005）
- [X] T039 [P] 在 `tests/integration/test_004_no_secrets_in_logs.py` 檢查 permission、network、mismatch 錯誤的 log／response 不含 token、JSON key、完整 Google body 或內部堆疊（憲章 II、FR-008）
- [X] T040 在 `scripts/verify_diagrams.py` 將 `"004"` 加入 `ACTIVE_FEATURES`，依 verifier 結果同步修正圖表與 source；執行 `java -Djava.awt.headless=true -jar plantuml.jar -charset UTF-8 "./diagrams/*.puml"` 全量重生 PNG，確認每張寬高都小於 4096 px（Setup；憲章 VIII）
- [X] T041 [P] 在 `README.md` 補上搶答結束後寫回／CSV 操作、編輯者權限與「版面改動需新活動重匯」提醒；不得加入真實通行碼、金鑰路徑或帳戶內容（Setup；支援 FR-002、FR-007、FR-010）
- [X] T042 執行 `python -m pytest`、`python -m ruff check .`、`python -m ruff format --check .`、`python -m mypy`、`python scripts/verify_diagrams.py` 與 `git diff --check main...HEAD`，把結果寫入本文件 Final checkpoint；任何失敗不得交付（Setup；憲章 III、VII、VIII）
- [X] T043 依 `specs/004-export-buzz-results/quickstart.md` 以 Google 試算表複製品手動驗證 AC-001～AC-011 與 SC-002、SC-003、SC-006，將活動代碼、成功題數／格數與 CSV 行數記錄於本文件，不記錄答案、通行碼或金鑰

**Final Checkpoint**：自動化品質關卡全綠，真實複製品完成一次寫回與 CSV 下載，004 可以交付示範。

**自動化結果（2026-11-26）**：`.venv/bin/python -m pytest` → 654 passed、0 failed、1 warning（11.07 秒）；`ruff check .`、`mypy`、`verify_diagrams.py`、`git diff --check` 均通過。PlantUML 以暫存 Java 21 全量重生，所有 PNG 寬高皆小於 4096 px。T043 等待以 Google 試算表複製品進行真實手動驗證。

> **審查更正**：code review 時以 `git diff --check main...HEAD` 檢查，實際有 3 個 `test_004_*` 檔案結尾多一行空白；
> 另 `ruff format --check .` 有 8 個檔案未格式化（當時 T042 未列入此指令）。兩者已於下方審查修正處理，T042 的指令清單也已補上
> `ruff format --check .` 並改為比對 `main...HEAD`。

**審查修正後（2026-11-26，Windows 11）**：`python -m pytest` → 680 passed、0 failed、1 warning（含 node --test 67 個前端測試）；
`ruff check .`、`ruff format --check .`、`mypy`、`verify_diagrams.py`、`git diff --check main...HEAD` 均通過。001～003
未變更 `.puml` 的 PNG 已還原為 main 版本；`003-component.png` 與 004 的 PNG 以本機 `java -jar plantuml.jar -charset UTF-8`
重新產生（Microsoft JhengHei 字型），寬高皆小於 4096 px。

**真實複製品流程驗證（2026-11-26）**：活動代碼 `448863`；成功題數 2、寫入儲存格 3、CSV 5 行（含標題列）。已確認進行中 POST 為 409、學生 POST 為 403、連續 3 次寫回摘要與位置一致，並從 Google Sheets 讀回確認題組 2 格、單題 1 格及未搶答題空白；原始範例未修改。

**真實權限切換完成（2026-11-26）**：另以個人雲端硬碟中的獨立副本執行活動 `730701`，匯入時 `writable=false`；檢視者權限寫回得到 422 `SHEET_WRITE_DENIED` 且含編輯者提示。將同一副本恢復為編輯者後，未重新匯入即成功寫回 1 題／1 格，並以 Google Sheets 畫面確認版面與寫入位置。共用資料夾及原始範例權限皆未變更，T043 完成。

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 Setup**：立即開始。
- **Phase 2 Foundation**：依賴 Phase 1，阻擋所有 user story。
- **US1（Phase 3）**：依賴 Foundation，是 MVP 與正常寫回路徑。
- **US2（Phase 4）**：依賴 Foundation 與 US1 endpoint；補完安全／權限負向路徑。
- **US3（Phase 5）**：依賴 Foundation；可與 US1／US2 後半平行，但本計畫依優先度在 US2 後實作。
- **Polish（Phase 6）**：依賴所有要交付的 stories。

### User Story Dependency Graph

```text
Setup → Foundation ─┬→ US1（寫回 MVP）→ US2（權限與錯誤）─┐
                    └→ US3（CSV）──────────────────────────┴→ Polish
```

### Within Each User Story

- 測試先建立並確認因缺少功能而失敗，再寫 production code。
- Domain／共用 context 先於 service；service 先於 controller；controller 先於前端整合。
- 每個 story checkpoint 都執行完整 `python -m pytest`，不是只跑 004。
- 不跨 checkpoint 留下未提交的 production code；每個 Phase 使用一個可回復的 logical commit。

### Parallel Opportunities

- Phase 1：T002、T003 可在不同檔案平行。
- Phase 2：T005、T006 可平行；T007 完成後 T008／T009 再整合。
- US1：T012、T013、T014 可平行；T016、T018 可在 service 實作期間平行。
- US2：T022、T023、T024 可平行。
- US3：T030、T031、T032 可平行。
- Polish：T038、T039、T041 可平行，T040／T042／T043 依序收尾。

---

## Parallel Examples

### US1

```text
T012：寫回整合測試（tests/integration/test_004_us1_sheet_export.py）
T013：POST 契約測試（tests/contract/test_004_result_export_contract.py）
T014：確認取消前端測試（tests/frontend/result_export_panel.test.mjs）
```

### US2

```text
T022：權限／階段整合測試
T023：Google gateway 寫入錯誤分流單元測試
T024：401／403／409／422／502 契約測試
```

### US3

```text
T030：CSV builder 單元測試
T031：CSV endpoint 整合測試
T032：授權下載前端測試
```

---

## Implementation Strategy

### MVP First（US1）

1. 完成 Setup 與 Foundation。
2. 完成 US1 正常寫回、確認與成功摘要。
3. 跑完整測試並以 Fake gateway 驗證單題、題組、未搶答、重複寫回。
4. 此 checkpoint 已可展示核心價值，但尚不能稱為完整交付；US2 的權限失敗與 US3 CSV 仍必須完成。

### Incremental Delivery

1. Foundation：資料對應可驗證且零副作用。
2. US1：老師可安全確認並正常寫回。
3. US2：負向與授權重試完整，外部文件修改受到保護。
4. US3：提供不依賴 Google 寫入權限的 CSV 備份。
5. Polish：效能、安全、圖表與真實複製品驗證後交付。

## Notes

- `[P]` 只代表檔案與前置依賴允許平行，不代表略過 Phase checkpoint。
- Google 真實試算表只在 T043 使用複製品；所有自動化測試使用 Fake gateway。
- `QuestionSet.writable` 是匯入時快照，任何 task 都不得用它阻擋實際寫入重試。
- 不把老師通行碼、服務帳戶 JSON、token、試算表答案或完整 URL 寫入 commit／測試報告。
- 每個 task 或合理的小群組完成後提交；Phase 結束推送 `004-export-buzz-results` 分支。
