# 最終測試回報：子功能 004 匯出搶答結果

**任務**：T042（憲章原則 III、VI）；比照 002、003 補上（code review）
**日期**：2026-11-26
**分支**：`004-export-buzz-results`

## 執行環境

| 項目 | 組員（開發） | 審查者（code review 修正後） |
|------|--------------|------------------------------|
| 作業系統 | macOS | Windows 11 |
| Python | 專案根目錄 `.venv` | 3.14.3（專案根目錄 `.venv`） |
| Node.js | — | v26.13.0 |
| FastAPI | 0.165.0 | 0.165.0 |

## 測試指令與結果

```powershell
python -m pytest
```

```text
======================= 680 passed, 1 warning in 13.15s ========================
```

- **通過 680、失敗 0、略過 0**（Windows，審查修正後）。組員在 Mac 上、審查修正前為 654 passed；審查者在 Windows 上
  執行修正前的版本（commit `3f5a515`）同樣為 654 passed。
- 003 完成時為 610 個，004 新增 70 個 pytest 測試（名稱以 `test_004_` 開頭為主；另有 002 gateway 與錯誤碼總數的
  相關調整）。
- **警告 1 則**：Starlette 的棄用提示（`starlette.testclient` 建議改裝 `httpx2`），來自第三方套件，與 001～003 相同，
  不影響結果。
- **前端**：`tests/frontend/test_node_suite.py` 以 `node --test` 執行 67 個前端測試（004 新增 10 個：
  `api_client_download.test.mjs` 3 個、`result_export_panel.test.mjs` 5 個、`view_state.test.mjs` 2 個），全部通過。
- **不連線 Google、不使用真實憑證**：004 的自動化測試一律使用 `FakeGuidedNotesGateway`（`tests/support/export_helpers.py`
  建立題目位置與搶答結果）；`GoogleSheetsGateway` 的寫入測試使用模擬的 HTTP session。

### 各類測試數量（001～004）

| 類別 | 目錄 | pytest 測試數 |
|------|------|--------------:|
| 單元測試 | `tests/unit/` | 429 |
| 整合測試 | `tests/integration/` | 189 |
| 契約測試 | `tests/contract/` | 61 |
| 前端（node --test，1 個 pytest 測試內含 67 個） | `tests/frontend/` | 1 |
| **合計** | | **680** |

### 品質檢查

| 指令 | 結果 |
|------|------|
| `ruff check .` | All checks passed! |
| `ruff format --check .` | 186 files already formatted |
| `mypy`（strict） | Success: no issues found in 50 source files |
| `python scripts/verify_diagrams.py`（`ACTIVE_FEATURES = ("001", "002", "003", "004")`） | 圖表與程式一致 |
| `git diff --check main...HEAD` | 無輸出（通過） |

## 驗收準則與測試對應（憲章原則 VI）

除特別註明外，測試函式皆為 `test_004_` 開頭（以下省略前綴），所在檔案見最右欄的簡稱：
`us1`＝`tests/integration/test_004_us1_sheet_export.py`、`us2`＝`test_004_us2_access_and_errors.py`、
`us3`＝`test_004_us3_csv.py`、`perf`＝`test_004_performance.py`、`contract`＝`tests/contract/test_004_result_export_contract.py`、
`svc`＝`tests/unit/test_004_result_export_service.py`、`csv`＝`tests/unit/test_004_result_csv_builder.py`、
`gw`＝`tests/unit/test_002_google_sheets_gateway.py`、`node`＝`tests/frontend/*.test.mjs`。

| AC | 內容 | 測試 | 檔案 |
|----|------|------|------|
| AC-001 | 單題答案寫入匯入時記錄的位置 | `ac_001_single_answer_uses_imported_position`；`ac_001_sheet_export_response_matches_contract` | us1、contract |
| AC-002 | 題組答案依子填空編號寫入各自位置 | `ac_002_group_answers_use_each_recorded_position`；`build_writes_maps_single_group_and_skips_unanswered` | us1、svc |
| AC-003 | 未搶答題目的原內容不變 | `ac_003_unanswered_question_sends_no_write`、`ac_003_all_unanswered_succeeds_without_google_request` | us1 |
| AC-004 | 只有檢視權限時說明需授予編輯者、試算表不變 | `ac_004_write_permission_denied_has_instructions_and_no_side_effect`；`ac_004_permission_error_uses_error_contract`；`test_write_cells_permission_denied`（gateway） | us2、contract、gw |
| AC-005 | 搶答進行中寫回被拒並說明必須先結束搶答 | `ac_005_in_progress_activity_is_rejected_without_write`（含 details「請先按『結束搶答』」）；`ac_005_ongoing_export_uses_error_contract` | us2、contract |
| AC-006 | 學生要求寫回或下載被拒、不回傳老師資料 | `ac_006_student_is_forbidden_without_leaking_results`、`ac_006_student_cannot_download_csv`；`ac_006_student_export_error_has_no_result_data`；`test_004_ac_006：下載錯誤保留伺服器統一錯誤且不建立檔案` | us2、us3、contract、node |
| AC-007 | CSV 每題一列、題組依標籤排列、未搶答留空 | `ac_007_teacher_download_has_bom_headers_and_parseable_rows`；`csv_has_header_question_order_group_answers_and_unanswered_row`；`test_004_ac_007：下載以 Authorization header 傳 token 並採用檔名` | us3、csv、node |
| AC-008 | 確認框按取消時不送出寫入 | `test_004_ac_008：取消確認時不得送出寫回`、`寫回確認文字包含三項必要提醒` | node |
| AC-009 | 重複寫回覆寫相同位置、不新增位置 | `ac_009_three_exports_overwrite_the_same_positions`；`sc_004_repeated_fifty_question_export_uses_same_positions_under_ten_seconds` | us1、perf |
| AC-010 | 題號或子填空無法對應時整次拒絕、不猜位置 | `ac_010_mismatched_question_data_is_rejected_before_write`；`ac_010_rejects_every_mapping_mismatch_before_gateway` | us2、svc |
| AC-011 | 匯入時只有檢視權限、之後改為編輯者可直接寫回 | `ac_011_stale_not_writable_snapshot_does_not_block_retry` | us2 |

**11 條驗收準則都有至少一個自動化測試**。AC-008 的確認框行為由 Node 測試涵蓋純邏輯，畫面操作另由
quickstart 情境 2 手動驗證（[quickstart-validation.md](quickstart-validation.md)）。

### 功能需求補充（code review 後新增或更名）

| FR | 內容 | 測試 | 檔案 |
|----|------|------|------|
| FR-001 | 準備中就結束、已建立新活動取代該場時，寫回與 CSV 都被拒絕並說明原因 | `fr_001_activity_without_exportable_results_is_rejected`（參數化 2 情境 × 2 端點）；`export_context_rejects_activity_without_results`（準備中、進行中、準備中就結束） | us2、svc |
| FR-010 | 進行中的活動不能下載 CSV | `fr_010_in_progress_activity_cannot_download_csv` | us3 |
| FR-012 | CSV 正確處理逗號、雙引號、換行，並防止公式注入 | `csv_round_trips_commas_quotes_newlines_and_formula_prefixes`、`csv_neutralizes_cells_starting_with_formula_triggers`、`csv_keeps_cells_without_formula_triggers`、`csv_neutralizes_group_name_and_single_answer` | csv |

## 成功標準

| SC | 內容 | 測試 |
|----|------|------|
| SC-001 | 最多 50 題，10 秒內看到寫回成功或具體錯誤 | `test_004_performance.py::test_004_sc_004_repeated_fifty_question_export_uses_same_positions_under_ten_seconds`（3 次寫回合計 < 10 秒）；`test_004_sc_001_mapping_and_csv_for_fifty_questions_under_two_seconds` |
| SC-002 | 成功答案 100% 寫入匯入時位置，未搶答與其他儲存格不變 | `test_004_us1_sheet_export.py`（AC-001～AC-003）；組員以 Google 試算表複製品驗證（quickstart 情境 3） |
| SC-003 | 學生、進行中、無編輯權限的寫回 100% 被拒且無變更 | `test_004_us2_access_and_errors.py`（AC-004～AC-006、FR-001）；`test_003_buzz_contract.py::test_003_unauthorized_requests_rejected`（含 004 的 2 個端點） |
| SC-004 | 重複寫回 3 次，位置一致、不新增資料 | `test_004_sc_004_repeated_fifty_question_export_uses_same_positions_under_ten_seconds`、`test_004_ac_009_three_exports_overwrite_the_same_positions` |
| SC-005 | 50 題 CSV 2 秒內產生，每題一列、各欄不錯位 | `test_004_sc_001_mapping_and_csv_for_fifty_questions_under_two_seconds`；`csv_round_trips_commas_quotes_newlines_and_formula_prefixes` |
| SC-006 | 不手動複製即可完成，並看得出成功或下一步 | `result_export_panel.test.mjs`（成功摘要、錯誤 details）；quickstart 情境 3～7 |

## 憲章原則對照

- **原則 I（錯誤訊息）**：`test_004_error_codes.py` 逐字比對 3 個新錯誤碼與契約；`SHEET_WRITE_DENIED` 的 details 說明要分享給哪個
  服務帳戶並設為「編輯者」；沿用的 `RESULTS_NOT_AVAILABLE` 在 details 依階段說明原因與修正方式（code review #6）。
- **原則 II（機敏資料）**：`test_004_no_secrets_in_logs.py` 檢查權限、網路與資料不一致錯誤的 log／回應不含 token、金鑰或內部物件。
- **原則 IV（伺服器為唯一權威）**：兩個端點都在 `test_003_buzz_contract.py` 的 `PROTECTED_ENDPOINTS`，由
  `test_003_unauthorized_requests_rejected` 各測「沒有 token → 401」「學生 → 403」；`ResultExportService` 每次請求都重新
  檢查角色、階段與資料對應。
- **原則 V（不寫死位置）**：寫回只使用 002 匯入時記錄的 `Blank.cell`；測試資料刻意把位置放在 AB 欄的插入列之後。
- **原則 VIII（圖表）**：`verify_diagrams.py` 已啟用 004，類別圖雙向一致；004 的 4 張 PNG 與 `003-component.png` 以本機
  PlantUML（Microsoft JhengHei）重新產生，寬高皆小於 4096 px（004-class 2151×1259、004-component 2080×1257、
  004-sequence-download-csv 1660×1089、004-sequence-export-sheet 2562×1903、003-component 4000×988）。
