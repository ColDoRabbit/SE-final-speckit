# 最終測試回報：子功能 003 搶答流程與即時同步

**任務**：T055（憲章原則 III、VI）
**日期**：2026-11-25
**分支**：`003-buzz-realtime-sync`

## 執行環境

| 項目 | 版本 |
|------|------|
| Python | 3.14.3（專案根目錄 `.venv`） |
| Node.js | v26.13.0 |
| FastAPI | 0.165.0 |
| 作業系統 | Windows 11 |

## 測試指令與結果

```powershell
python -m pytest
```

```text
======================= 610 passed, 1 warning in 7.78s ========================
```

- **通過 610、失敗 0、略過 0**，連續執行 3 次結果相同。002 完成時為 454 個，003 新增 156 個 pytest 測試
  （名稱以 `test_003_` 開頭）。
- **警告 1 則**：Starlette 的棄用提示（`starlette.testclient` 建議改裝 `httpx2`），來自第三方套件，與 001、
  002 相同，不影響結果。
- **前端**：`tests/frontend/test_node_suite.py` 以 `node --test` 執行 57 個前端測試（003 新增 25 個，
  皆在 `view_state.test.mjs`），全部通過。
- **不連線 Google、不使用真實憑證**：003 的測試以 002 的學習單產生器與解析器建立題目（`tests/support/buzz_helpers.py`）。

### 各類測試數量（001＋002＋003）

| 類別 | 目錄 | pytest 測試數 |
|------|------|--------------:|
| 單元測試 | `tests/unit/` | 388 |
| 整合測試 | `tests/integration/` | 168 |
| 契約測試 | `tests/contract/` | 53 |
| 前端（node --test，1 個 pytest 測試內含 57 個） | `tests/frontend/` | 1 |
| **合計** | | **610** |

### 品質檢查

| 指令 | 結果 |
|------|------|
| `ruff check .` | All checks passed! |
| `ruff format --check .` | 159 files already formatted |
| `mypy`（strict） | Success: no issues found in 46 source files |
| `python scripts/verify_diagrams.py`（`ACTIVE_FEATURES = ("001", "002", "003")`） | 圖表與程式一致 |

## 驗收準則與測試對應（憲章原則 VI）

除特別註明外，測試函式皆為 `test_003_` 開頭（以下省略前綴），所在檔案見最右欄的簡稱：
`us1`＝`tests/integration/test_003_us1_phase.py`、`us2`＝`test_003_us2_submit.py`、
`us3`＝`test_003_us3_visibility.py`、`us4`＝`test_003_us4_board.py`、`us5`＝`test_003_us5_sync_results.py`、
`con`＝`test_003_concurrency.py`、`contract`＝`tests/contract/test_003_buzz_contract.py`、`node`＝
`tests/frontend/view_state.test.mjs`。

| AC | 內容 | 測試 | 檔案 |
|----|------|------|------|
| AC-001 | 開始後學生 5 秒內切換為作答畫面 | `ac_001_students_switch_to_answer_sheet`；`sc_001_sc_004_forty_students_six_groups` | us1、SC |
| AC-002 | 先後送出同一題，先送者搶到 | `ac_002_first_group_wins` | us2 |
| AC-003 | 幾乎同時送出只有一組成功、各畫面一致 | `ac_003_six_groups_twenty_rounds_one_winner_each` | con |
| AC-004 | 題組只填一個子填空被拒 | `ac_004_group_question_needs_every_blank`；`group_with_one_blank_missing`（單元） | us2 |
| AC-005 | 學生要求其他組答案被拒 | `ac_005_students_cannot_choose_another_group`、`ac_005_results_only_after_the_end` | us3、us5 |
| AC-006 | 結束後所有畫面顯示已結束、無法再送出 | `ac_006_end_switches_everyone_to_ended`、`ac_006_cannot_submit_after_end` | us1、us2 |
| AC-007 | 結束後學生看到每題搶到的組別與答案 | `ac_007_results_list_every_question` | us5 |
| AC-008 | 沒有題目無法開始 | `ac_008_cannot_start_without_questions`；`start_without_questions`（單元） | us1 |
| AC-009 | 進行中或已結束再開始被拒並說明階段 | `ac_009_cannot_start_twice_or_end_while_preparing`；`start_rejected_when_not_preparing`（單元） | us1 |
| AC-010 | 確認框取消時維持進行中 | `shouldEndBuzz：確認框按取消時不送出結束請求`；quickstart 情境 10 | node、手動 |
| AC-011 | 學生無法開始或結束搶答 | `ac_011_students_cannot_start_or_end`；`unauthorized_requests_rejected` | us1、contract |
| AC-012 | 同組多人同時送出只採計一筆 | `ac_012_same_group_members_at_once` | con |
| AC-013 | 同組成員 5 秒內看到本組搶答成功 | `ac_013_teammate_sees_own_group_won` | us2 |
| AC-014 | 未加入或已離開的學生被拒 | `ac_014_students_outside_a_group_are_rejected` | us2 |
| AC-015 | 只有空白或超過 200 字被拒 | `ac_015_blank_or_too_long_single_answer` | us2 |
| AC-016 | 作答畫面只顯示題號與子填空編號 | `ac_016_sheet_has_numbers_and_labels_only` | us2 |
| AC-017 | 本組已搶到再送被拒、答案不變 | `ac_017_own_group_cannot_change_answer` | us2 |
| AC-018 | 學生收到的資料不含其他組答案 | `ac_018_student_receives_no_answers`（含對照組 `control_group_proves_the_scan_works`） | us3 |
| AC-019 | 學生要求老師總覽被拒 | `ac_019_students_cannot_read_the_teacher_board`；`unauthorized_requests_rejected` | us3、contract |
| AC-020 | 老師 5 秒內看到新的搶答成功與答案 | `ac_020_teacher_sees_new_winner_live` | us4 |
| AC-021 | 老師重新整理後仍看到總覽與各組狀況 | `ac_021_board_after_refresh_matches_latest_push`；`groupSummaryRows：依組別順序列出各組搶到的題號` | us4、node |
| AC-022 | 重新整理後畫面依目前階段還原 | `ac_022_reconnect_gets_current_state` | us5 |
| AC-023 | 進行中加入的學生看到目前狀態 | `ac_023_late_joiner_sees_current_state` | us5 |
| AC-024 | 結束後老師看得到結果直到建立新活動 | `ac_024_teacher_sees_results_until_new_activity` | us5 |
| AC-025 | 準備中就結束維持 001 行為 | `ac_025_ended_while_preparing_keeps_001_behavior`；`waitingViewReaction：準備中就結束…` | us5、node |
| AC-026 | 進行中建立新活動，學生切換為結果 | `ac_026_new_activity_during_quiz_shows_results`；`waitingViewReaction：曾開始搶答的活動結束時切換為搶答結果` | us5、node |
| AC-027 | 新活動沒有舊活動的作答 | `ac_027_new_activity_starts_without_answers` | us5 |
| AC-028 | 可依任意順序作答 | `ac_028_any_order_without_teacher` | us2 |
| AC-029 | 已被搶答的題目拒絕其他組、顯示搶到的組別 | `ac_029_other_group_sees_who_won_but_not_the_answer` | us2 |

**29 條驗收準則都有至少一個自動化測試**；AC-010 的確認框行為由 Node 測試涵蓋純邏輯，畫面操作另由
quickstart 情境 10 手動驗證（[quickstart-validation.md](quickstart-validation.md)）。

## 成功標準

| SC | 內容 | 測試 |
|----|------|------|
| SC-001 | 40 名學生、6 組，開始與結束後 100% 畫面 5 秒內切換 | `tests/integration/test_003_sc_001_sync_scale.py` |
| SC-002 | 6 組同時送出、20 輪，每輪恰好一組成功且結果一致 | `test_003_concurrency.py::test_003_ac_003_six_groups_twenty_rounds_one_winner_each` |
| SC-003 | 學生取得他組答案或老師總覽的請求 100% 被拒；推播不含他組答案 | `test_003_us3_visibility.py`、`contract::unauthorized_requests_rejected` |
| SC-004 | 送出後 2 秒內得到結果；老師與同組 5 秒內更新 | `test_003_sc_001_sync_scale.py`（量測 HTTP 往返與推播時間） |
| SC-005 | 9 種被拒情境都說明原因與修正方式、不產生作答紀錄 | `tests/integration/test_003_sc_005_rejections.py`（參數化 9 種情境） |

## 憲章原則對照

- **原則 I（錯誤訊息）**：`test_003_error_codes.py` 逐字比對 12 個錯誤碼與契約，並檢查每個訊息都說明修正方式。
- **原則 IV（伺服器為唯一權威）**：`test_003_unauthorized_requests_rejected` 對 6 個端點各測「沒有 token →
  401」「角色不符 → 403」；`test_003_protected_endpoints_cover_every_buzz_route` 確保新增端點必須列入。
  判定路徑以 `test_003_atomicity.py` 檢查同步、不含 `await`。
- **原則 VIII（圖表）**：`verify_diagrams.py` 已啟用 003，類別圖雙向一致；組件圖 PNG 4036×997、類別圖
  2492×2493、三張時序圖皆未超過 4096 px。

## 2026-11-29 需求修正後（tasks Phase 9、T080）

**分支**：`fix/003-hide-other-groups-status`；依 spec Clarifications Session 2026-11-29、research R-37。上方
2026-11-25 的紀錄保留為修正前的歷史紀錄，以本節為準。

```text
======================= 697 passed, 1 warning in 11.89s =======================
```

- **通過 697、失敗 0、略過 0**（Windows 11，Python 3.14.3）。Phase 9 開始前為 680 個測試，其中 9 個為預期中的
  失敗（文件與類別圖已改為新設計、程式尚未修改，開發者已同意）；Phase 9 完成後全部通過，新增 17 個 pytest 測試。
- **前端**：`node --test` 共 71 個（Phase 9 前 67 個）。
- 各類 pytest 測試數：單元 439、整合 196、契約 61、前端 1（內含 71 個 Node 測試）。

| 指令 | 結果 |
|------|------|
| `ruff check .` | All checks passed! |
| `ruff format --check .` | 186 files already formatted |
| `mypy`（strict） | Success: no issues found in 50 source files |
| `python scripts/verify_diagrams.py`（`ACTIVE_FEATURES = ("001", "002", "003", "004")`） | 圖表與程式一致 |

### 驗收準則對應的變更

| AC | 內容（修正後） | 測試 | 檔案 |
|----|----------------|------|------|
| AC-002 | 兩組先後送出同一題都成功，第一組為搶答成功 | `ac_002_first_group_wins` | us2 |
| AC-003 | 6 組同時送出都成功、只有一組搶答成功，老師總覽與結果一致 | `ac_003_six_groups_twenty_rounds_one_winner_each` | con |
| AC-012 | 同組多人同時送出只採計一筆，其他人「本組已送出這一題」 | `ac_012_same_group_members_at_once` | con |
| AC-013 | 同組成員 5 秒內看到該題「已送出」 | `ac_013_teammate_sees_own_group_submitted` | us2 |
| AC-017 | 本組已送出再送被拒、答案不變 | `ac_017_own_group_cannot_change_answer` | us2 |
| AC-018 | 學生收到的推播與回應沒有其他組的作答資訊；其他組送出時沒有任何推播 | `ac_018_student_receives_no_answers`、`ac_018_other_groups_submissions_do_not_change_the_sheet`（對照組 `control_group_proves_the_scan_works`） | us3 |
| AC-023 | 中途加入只看到本組「未作答／已送出」 | `ac_023_late_joiner_sees_only_own_group`、`ac_023_late_joiner_sees_current_state` | us3、us5 |
| AC-029 | 已被搶答的題目照常送出，回應與搶答成功者相同 | `ac_029_other_group_can_still_submit_a_won_question`、`ac_029_winner_and_loser_get_identical_responses` | us2、us3 |
| AC-030 | 老師總覽依收到順序列出所有作答，只有第一筆搶答成功 | `ac_030_teacher_sees_every_submission_in_received_order`；`boardRows：每題依收到順序列出所有作答…` | us4、node |
| AC-031 | 結果只含搶答成功的作答（含 004 的寫回與 CSV） | `ac_031_results_only_contain_the_winner`；`test_004_writes_only_the_winning_answers`、`test_004_csv_contains_only_the_winning_answers` | us5、004 |

**31 條驗收準則都有至少一個自動化測試**。其他 AC 的測試名稱不變。

- **原則 I（錯誤訊息）**：003 的錯誤碼改為 11 個（移除 `QUESTION_ALREADY_TAKEN`），`test_003_error_codes.py`
  仍逐字比對契約；`ALREADY_SUBMITTED` 的訊息只提及本組。
- **SC-003**：`find_status_leaks`（`tests/support/buzz_helpers.py`）掃描學生端資料中其他組的作答資訊；
  SC-004 另檢查其他組學生不會收到送出者的推播（`test_003_sc_001_sync_scale.py`）。
- **SC-005**：被拒情境改為 8 種（移除「已被其他組搶答」），並確認送出其他組已搶答的題目會產生作答紀錄。
- **原則 VIII（圖表）**：003 的五張圖表已依 R-37 更新並重新產生 PNG（組件圖 4000×982、類別圖 2552×2529，
  皆未超過 4096 px），`verify_diagrams.py` 雙向一致。
