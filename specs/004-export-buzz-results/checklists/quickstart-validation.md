# Quickstart 手動驗證紀錄：子功能 004 匯出搶答結果

**任務**：T043（AC-001～AC-011；SC-002、SC-003、SC-006）
**分支**：`004-export-buzz-results`
**情境來源**：[quickstart.md](../quickstart.md)「手動驗證情境」1 ~ 8

## 驗證方式

| 方式 | 說明 |
|------|------|
| 組員人工驗證（Mac） | 2026-11-26，審查修正前的版本（commit `3f5a515`）。以 Google 試算表的複製品執行：活動 `448863` 驗證寫回、重複寫回、CSV 與拒絕情境；另以個人雲端硬碟中的獨立副本執行活動 `730701` 驗證權限切換。原始範例與共用資料夾權限皆未變更。結果原記錄於 [tasks.md](../tasks.md) 的 Final Checkpoint，此表逐項整理 |
| 審查者人工驗證（Windows） | 2026-11-26，審查修正後的版本（commit `9614d67`）。審查者在 Windows 11 上以真實 Google 試算表實際操作情境 1～8，全部通過 |
| 自動化測試 | 每個情境另有對應的 pytest／Node 測試（右欄），由 `python -m pytest` 執行，不連線 Google |

組員沒有記錄的情境或細節標示「未記錄」，不代為推定結果。審查修正後，情境 1 的錯誤多了 details 說明
（code review #6），CSV 中以 `=`、`+`、`-`、`@` 等開頭的欄位會加上前置 `'`（code review #3）；組員的驗證早於這兩項修正，審查者的驗證則在修正之後。

## 逐項紀錄

| # | 情境 | 對應 | 組員人工驗證（Mac） | 審查者人工驗證（Windows） | 自動化測試 |
|---|------|------|---------------------|---------------------------|------------|
| 1 | 搶答進行中直接呼叫 POST 寫回 | AC-005 | 通過：進行中 POST 回 409（活動 `448863`）；錯誤訊息內容與試算表是否不變未記錄 | 通過 | `test_004_ac_005_in_progress_activity_is_rejected_without_write` |
| 2 | 結束後按「寫回」，在確認框按取消 | AC-008 | 未記錄 | 通過 | Node：`test_004_ac_008：取消確認時不得送出寫回` |
| 3 | 再按「寫回」並確認 | AC-001～AC-003 | 通過：成功 2 題、寫入 3 個儲存格；從 Google Sheets 讀回確認題組 2 格、單題 1 格，未搶答題為空白（活動 `448863`） | 通過 | `test_004_ac_001_single_answer_uses_imported_position`、`test_004_ac_002_group_answers_use_each_recorded_position`、`test_004_ac_003_unanswered_question_sends_no_write` |
| 4 | 不修改結果，再寫回 3 次 | AC-009、SC-004 | 通過：連續 3 次寫回的摘要與位置一致（活動 `448863`） | 通過 | `test_004_ac_009_three_exports_overwrite_the_same_positions` |
| 5 | 把服務帳戶改為「檢視者」後寫回 | AC-004 | 通過：匯入時 `writable=false`；寫回得到 422 `SHEET_WRITE_DENIED`，且含「編輯者」提示（活動 `730701`） | 通過 | `test_004_ac_004_write_permission_denied_has_instructions_and_no_side_effect` |
| 6 | 不重新匯入，改回「編輯者」並重試 | AC-011 | 通過：未重新匯入即成功寫回 1 題／1 格，並在 Google Sheets 畫面確認版面與寫入位置（活動 `730701`） | 通過 | `test_004_ac_011_stale_not_writable_snapshot_does_not_block_retry` |
| 7 | 按「下載結果 CSV」 | AC-007 | 已下載：CSV 共 5 行（含標題列）（活動 `448863`）；檔名與欄位內容格式未記錄 | 通過 | `test_004_ac_007_teacher_download_has_bom_headers_and_parseable_rows` |
| 8 | 以學生 token 直接呼叫兩個老師端點 | AC-006 | 部分記錄：學生 POST 寫回回 403（活動 `448863`）；學生 GET CSV 未記錄 | 通過 | `test_004_ac_006_student_is_forbidden_without_leaking_results`、`test_004_ac_006_student_cannot_download_csv` |

## 額外檢查

- 組員確認原始範例試算表未被修改，手動驗證只操作複製品（tasks.md Final Checkpoint）。
- 紀錄中只保留活動代碼、題數、儲存格數與 CSV 行數，不記錄答案、通行碼或金鑰（tasks.md T043）。
