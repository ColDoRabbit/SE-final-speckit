# 最終測試回報：子功能 002 匯入 Guided Notes

**任務**：T051（憲章原則 III、VI）
**日期**：2026-11-25
**分支**：`002-guided-notes-import`

## 執行環境

| 項目 | 版本 |
|------|------|
| Python | 3.14.3（專案根目錄 `.venv`） |
| Node.js | v26.13.0 |
| google-auth／requests | 2.63.1／2.34.2 |
| 作業系統 | Windows 11 |

## 測試指令與結果

```powershell
python -m pytest
```

```text
======================= 454 passed, 1 warning in 10.12s =======================
```

- **通過 454、失敗 0、略過 0**（含 Phase 7 Convergence 新增的 18 個測試）。Phase 6 結束時為 436 個，連續執行
  3 次結果相同。
- **警告 1 則**：Starlette 的棄用提示（`starlette.testclient` 建議改裝 `httpx2`），來自第三方套件，與 001
  相同，不影響結果。
- **不連線 Google、不使用真實憑證**：所有 002 測試以 `FakeGuidedNotesGateway` 或模擬的 HTTP session
  執行；`test_002_ac_017_google_not_configured` 與 `test_002_no_secrets_in_logs.py` 使用真實的
  `GoogleSheetsGateway`，但以 monkeypatch 讓任何對外連線直接失敗（憲章原則 II、III）。

### 各類測試數量（001＋002）

| 類別 | 目錄 | pytest 測試數 |
|------|------|--------------:|
| 單元測試 | `tests/unit/` | 296 |
| 整合測試 | `tests/integration/` | 119 |
| 契約測試 | `tests/contract/` | 38 |
| 前端測試 | `tests/frontend/` | 1（內含 32 個 `node --test` 測試，全部通過；002 新增 8 個） |
| **合計** | | **454** |

001 結束時為 180 個；002 新增 274 個（含參數化展開；其中 7 個在 001 既有的 `tests/unit/test_verify_diagrams.py`）。

### 其他品質檢查

| 指令 | 結果 |
|------|------|
| `ruff check .` | All checks passed |
| `ruff format --check .` | 124 個檔案已符合格式 |
| `mypy`（strict） | 42 個原始檔沒有問題 |
| `python scripts/verify_diagrams.py` | 圖表與程式一致（001、002 雙向；T049 起預設包含 002） |
| `java -jar plantuml.jar -charset UTF-8 "./diagrams/*.puml"` | 全部 PNG 寬高 ≤ 4096 px（最大為 `002-class.png` 3123×2508） |

## 驗收準則與測試的對應（憲章原則 VI）

每條 AC 至少一個測試；測試函式名稱以 `test_002_ac_###_` 開頭。AC-022 已於 2026-11-24 移除，不使用。

| AC | 測試數 | 測試（檔案::函式） |
|----|------:|------|
| AC-001 | 2 | `test_002_guided_notes_parser.py::test_002_ac_001_six_single_questions`；`test_002_us1_import.py::test_002_ac_001_six_singles` |
| AC-002 | 2 | `test_002_guided_notes_parser.py::test_002_ac_002_two_groups_and_two_singles`；`test_002_us1_import.py::test_002_ac_002_groups_and_singles` |
| AC-003 | 3 | `test_002_guided_notes_parser.py::test_002_ac_003_shifted_table_same_result`；`test_002_us1_import.py::test_002_ac_003_shifted_table_same_result`；`test_002_us3_blank_positions.py::test_002_ac_003_positions_follow_shift` |
| AC-004 | 2 | `test_002_us1_import.py::test_002_ac_004_invalid_url`；`test_002_us1_import.py::test_002_ac_004_no_permission` |
| AC-005 | 2 | `test_002_guided_notes_parser.py::test_002_ac_005_renamed_title_reports_missing_title`；`test_002_us1_import.py::test_002_ac_005_header_not_found` |
| AC-006 | 2 | `test_002_question_import_service.py::test_002_ac_006_in_progress_rejected_without_fetch`；`test_002_us1_import.py::test_002_ac_006_in_progress_rejected` |
| AC-007 | 2 | `test_002_us1_import.py::test_002_ac_007_student_is_rejected`；`test_002_us1_import.py::test_002_ac_007_missing_token_is_rejected` |
| AC-008 | 2 | `test_002_question_import_service.py::test_002_ac_008_reimport_replaces_whole_set`；`test_002_us1_import.py::test_002_ac_008_reimport_replaces` |
| AC-009 | 2 | `test_002_guided_notes_parser.py::test_002_ac_009_reordered_columns_extra_column_and_blank_rows_same_result`；`test_002_us1_import.py::test_002_ac_009_reordered_columns_same_result` |
| AC-010 | 2 | `test_002_guided_notes_parser.py::test_002_ac_010_no_question_numbers`；`test_002_us1_import.py::test_002_ac_010_no_questions` |
| AC-011 | 2 | `test_002_question_import_service.py::test_002_ac_011_format_error_keeps_previous_set`；`test_002_us1_import.py::test_002_ac_011_format_error_keeps_questions` |
| AC-012 | 1 | `test_002_us3_blank_positions.py::test_002_ac_012_single_blank_is_answer_cell_on_start_row` |
| AC-013 | 1 | `test_002_us3_blank_positions.py::test_002_ac_013_group_blanks_are_right_of_labels` |
| AC-014 | 2 | `test_002_us2_question_list.py::test_002_ac_014_student_cannot_get_list`；`test_002_us2_question_list.py::test_002_ac_014_missing_token` |
| AC-015 | 2 | `test_002_question_import_service.py::test_002_ac_015_no_activity_rejected_without_fetch`；`test_002_us1_import.py::test_002_ac_015_no_activity` |
| AC-016 | 2 | `test_002_question_import_service.py::test_002_ac_016_view_only_records_service_account`；`test_002_us1_import.py::test_002_ac_016_view_only_succeeds_with_reminder_data` |
| AC-017 | 1 | `test_002_us1_import.py::test_002_ac_017_google_not_configured` |
| AC-018 | 3 | `test_002_us1_import.py::test_002_ac_018_new_activity_has_no_questions`；`test_002_us2_question_list.py::test_002_ac_018_new_activity_shows_null`；`test_002_us2_question_list.py::test_002_ac_018_not_imported_is_null` |
| AC-019 | 1 | `test_002_us2_question_list.py::test_002_ac_019_list_survives_reload` |
| AC-020 | 2 | `test_002_guided_notes_parser.py::test_002_ac_020_invalid_labels`（4 組參數）；`test_002_us1_import.py::test_002_ac_020_invalid_blank_labels` |
| AC-021 | 2 | `test_002_guided_notes_parser.py::test_002_ac_021_half_width_labels`；`test_002_us1_import.py::test_002_ac_021_half_width_labels` |
| AC-023 | 2 | `test_002_question_import_service.py::test_002_ac_023_activity_ended_during_fetch`；`test_002_us1_import.py::test_002_ac_023_activity_ended_during_fetch` |
| AC-024 | 2 | `test_002_us2_question_list.py::test_002_ac_024_fallback_is_marked_in_list`；`test_002_us3_blank_positions.py::test_002_ac_024_label_merged_with_right_cell_uses_label_cell` |
| AC-025 | 1 | `test_002_us3_blank_positions.py::test_002_ac_025_answer_column_is_last_column` |
| AC-026 | 2 | `test_002_us3_blank_positions.py::test_002_ac_026_merged_single_answer_uses_top_left`；`test_002_us3_blank_positions.py::test_002_ac_026_single_answer_merged_from_above_uses_top_left` |
| AC-027 | 2 | `test_002_guided_notes_parser.py::test_002_ac_027_duplicate_numbers_report_rows`；`test_002_us1_import.py::test_002_ac_027_duplicate_numbers` |
| AC-028 | 3 | `test_002_guided_notes_parser.py::test_002_ac_028_gap_in_numbers_is_allowed`；`test_002_us1_import.py::test_002_ac_028_gap_in_numbers`；`test_002_us2_question_list.py::test_002_ac_028_missing_numbers_in_list` |
| AC-029 | 1 | `test_002_us1_import.py::test_002_ac_029_reads_worksheet_in_url` |
| AC-030 | 1 | `test_002_us1_import.py::test_002_ac_030_without_gid_reads_first_worksheet` |
| AC-031 | 1 | `test_002_us1_import.py::test_002_ac_031_worksheet_not_found` |

**30 條 AC 全部有對應測試。** 前端顯示邏輯（AC-016、AC-024、AC-028 的提醒文字、FR-018 的題型標示）另由
`tests/frontend/view_state.test.mjs` 的 8 個 `questionPanelState` 測試涵蓋。

## 成功標準（SC）

| SC | 測試 | 結果 |
|----|------|------|
| SC-001 | `test_002_sc_001_performance.py`：50 題（含 10 個題組）解析 < 50 毫秒、HTTP 匯入 < 1 秒 | 通過（假 gateway）；真實 Google 的 10 秒目標經開發者手動驗證通過（quickstart-validation.md） |
| SC-002 | `test_002_sc_002_variants.py::test_sc_002_count_kind_and_blanks`：範本＋4 份變形 | 通過（題數、題型、子填空數 100%） |
| SC-003 | `test_002_sc_002_variants.py::test_sc_003_every_position_is_correct`、`test_002_us3_blank_positions.py` | 通過（每個作答位置 100%） |
| SC-004 | `test_002_error_codes.py`（13 個錯誤碼與 contracts 逐字相同）、各 AC 測試的「題目不變」檢查、`test_002_no_secrets_in_logs.py` | 通過 |
| SC-005 | `test_002_sc_005_student_access.py`（4 種請求）、`test_student_receives_no_question_push` | 通過（100% 拒絕，回應與推播都不含題目資訊） |

## 尚未完成或待決定的事項

- **T050 真實 Google 手動驗證**：開發者於 2026-11-25 以自己的服務帳戶與測試用試算表執行，回報全部通過，
  見 [quickstart-validation.md](./quickstart-validation.md)。
- 分析與實作過程中提出的三項改進已於 Phase 7 Convergence（T052 ~ T054）修正：
  - 全形數字的題號與子填空標籤（「３」「（１）」）視同半形：`test_002_guided_notes_parser.py` 新增 8 個測試。
  - 3 個 Google 請求共用 10 秒總時限：`test_002_google_sheets_gateway.py` 新增 3 個測試。
  - 前端檔案加上 `Cache-Control: no-cache`：`test_002_static_cache.py` 7 個測試。
