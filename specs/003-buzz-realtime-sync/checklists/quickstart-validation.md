# Quickstart 手動驗證紀錄：子功能 003 搶答流程與即時同步

**任務**：T054（SC-001 ~ SC-005；AC-010）
**日期**：2026-11-25（假 gateway 預覽驗證與開發者人工驗證）
**分支**：`003-buzz-realtime-sync`
**情境來源**：[quickstart.md](../quickstart.md)「手動驗證情境」1 ~ 13

## 驗證方式

| 方式 | 說明 |
|------|------|
| 預覽伺服器＋假 gateway | 本機 port 8001 以 002 的 `FakeGuidedNotesGateway` 提供題目（4 題：第 1、2 題各 2 個子填空，第 3、4 題單題），不連線 Google、不讀任何金鑰。以 Claude Code 的內建瀏覽器開啟 1 個老師分頁與 1 ~ 2 個學生分頁實際操作，於 Phase 3 ~ 8 逐步執行 |
| 開發者人工驗證 | 開發者親手執行情境 1 ~ 13：1 個老師分頁、4 個學生分頁，題目以開發者自己的服務帳戶從真實的 Google 試算表匯入 |
| 自動化測試 | 每個情境另有對應的 pytest 測試（右欄），由 `python -m pytest` 執行 |

自動化測試與假 gateway 預覽都不連線 Google、不使用真實憑證；只有開發者人工驗證使用真實試算表，金鑰檔放在專案外，
未進入 repo。

**結論**：13 個情境在兩種驗證方式下全部通過。開發者人工驗證中，情境 1 與情境 5 的按鈕無法點擊，開發者認為合理
（見下表）。無法在畫面上精準重現的「同時送出」（AC-003、AC-012）由 `test_003_concurrency.py` 涵蓋
（6 組 × 20 輪、同組 3 人同時送出）。

## 逐項紀錄

| # | 情境 | 對應 | 瀏覽器操作結果（假 gateway） | 開發者人工驗證（2026-11-25） | 自動化測試 |
|---|------|------|------------------------------|------------------------------|------------|
| 1 | 未匯入題目就按「開始搶答」 | AC-008 | 通過：按鈕停用並提示「請先匯入題目，再開始搶答。」，活動仍為準備中 | 通過：「開始搶答」按鈕無法點擊，開發者認為合理（未匯入題目本來就不能開始搶答） | `test_003_ac_008_cannot_start_without_questions` |
| 2 | 匯入後按「開始搶答」 | AC-001、AC-016 | 通過：兩個學生分頁自動從「等待老師開始」切換為作答表；題組顯示（1）（2）輸入框、單題一個輸入框，沒有題目敘述 | 通過 | `test_003_ac_001_students_switch_to_answer_sheet`、`test_003_ac_016_sheet_has_numbers_and_labels_only` |
| 3 | 第一組在第 1 題只填（1）就送出 | AC-004 | 通過：「第 1 題：每個填空都必須填寫答案。（2）尚未填寫」 | 通過 | `test_003_ac_004_group_question_needs_every_blank` |
| 4 | 第一組填完第 1 題送出 | AC-002、AC-013、AC-020 | 通過：送出者顯示「本組搶答成功」；老師總覽立即出現「第一組 小明 （1）葉綠體；（2）二氧化碳」與時間 | 通過 | `test_003_ac_002_first_group_wins`、`test_003_ac_013_teammate_sees_own_group_submitted`、`test_003_ac_020_teacher_sees_new_winner_live` |
| 5 | 第二組再送出第 1 題 | AC-029 | 通過：第二組畫面第 1 題顯示「已被第一組搶答」並停用；直接呼叫 API 得到 409「這一題已被搶答，請選擇其他題目。」，details「已被第一組搶答」，回應不含第一組的答案；第二組正在輸入的文字在推播後仍保留 | 通過：第二組的第 1 題無法點擊送出，開發者認為合理（已被搶答的題目不能再送出） | `test_003_ac_029_other_group_sees_who_won_but_not_the_answer` |
| 6 | 第一組先送第 4 題再送第 2 題 | AC-028 | 通過：兩題都顯示「本組搶答成功」，不需老師開放（假學習單只有 4 題，以第 4 題代替第 6 題） | 通過 | `test_003_ac_028_any_order_without_teacher` |
| 7 | 學生分頁重新整理 | AC-022 | 通過：直接回到作答表，各題狀態保留 | 通過 | `test_003_ac_022_reconnect_gets_current_state` |
| 8 | 進行中用新分頁加入第二組 | AC-023 | 通過：加入後直接顯示「搶答進行中」與作答表，已被搶到的題目標示「已被第一組搶答」 | 通過 | `test_003_ac_023_late_joiner_sees_current_state` |
| 9 | 學生分頁呼叫老師總覽與結果 API | AC-005、AC-019 | 通過：總覽 403「權限不足。」；結果 409「搶答結束後才能查看結果。」；回應都不含答案 | 通過 | `test_003_ac_019_students_cannot_read_the_teacher_board`、`test_003_ac_005_results_only_after_the_end` |
| 10 | 按「結束搶答」後在確認框按取消 | AC-010 | 通過：確認訊息為「結束後學生無法再送出答案，確定要結束搶答嗎？」；取消後仍為進行中、未送出請求 | 通過 | Node：`shouldEndBuzz：確認框按取消時不送出結束請求` |
| 11 | 按「結束搶答」並確認 | AC-006、AC-007、AC-024 | 通過：學生分頁自動切換為搶答結果（未被搶答的題目顯示「沒有組別搶答」）；老師畫面顯示同一份結果；老師與學生重新整理後結果仍在 | 通過 | `test_003_ac_006_end_switches_everyone_to_ended`、`test_003_ac_007_results_list_every_question`、`test_003_ac_024_teacher_sees_results_until_new_activity` |
| 12 | 結束後學生再送出 | AC-006 | 通過：作答表已隱藏、畫面上沒有送出按鈕；直接呼叫 API 得到 409「搶答已結束，無法再送出答案；請等待老師公布搶答結果。」 | 通過 | `test_003_ac_006_cannot_submit_after_end` |
| 13 | 建立新活動 | AC-026、AC-027 | 通過：新活動為準備中，作答總覽清空，提示回到「請先匯入題目」 | 通過 | `test_003_ac_026_new_activity_during_quiz_shows_results`、`test_003_ac_027_new_activity_starts_without_answers` |

## 額外檢查

- **離開後重新整理**（analyze U1）：學生在結果畫面按「離開活動」後回到加入畫面；重新整理仍是加入畫面
  （伺服器對已離開的學生回 `NOT_IN_GROUP`）。自動化測試：`test_003_student_who_left_cannot_get_results`。
- **窄螢幕**：在 290 px 寬的畫面中，作答表、老師總覽與結果表都不產生整頁的水平捲軸；老師總覽的表格在自己的
  區塊內左右捲動。
- **主控台**：新開的分頁只出現刻意觸發的錯誤回應（例如情境 3 的 422、離開後的 409）；老師分頁中的
  「WebSocket connection failed」是前一次預覽伺服器停止時留下的重新連線紀錄，重新整理後即時推播正常。

## 2026-11-29 需求修正後的驗證（tasks T079）

需求修正後（spec Clarifications Session 2026-11-29；research R-37），情境 4、5、8、11 的預期結果已改為新行為
（見 [quickstart.md](../quickstart.md)）；上表 2026-11-25 的紀錄保留為修正前的歷史紀錄。

| # | 情境（修正後的預期） | 對應 | 瀏覽器操作結果（假 gateway，2026-11-29） | 開發者人工驗證（2026-11-29，需求修正後） | 自動化測試 |
|---|----------------------|------|------------------------------------------|------------------------------|------------|
| 4 | 送出後只看到「本組已送出，結果於搶答結束後公布」；其他組畫面不變；老師總覽標示搶答成功 | AC-002、AC-013、AC-018、AC-020 | 部分：第一組以 API 送出第 3 題，老師總覽顯示「第一組 小明」並標示「搶答成功」；送出者畫面的訊息以情境 5 的第二組驗證 | 通過 | `test_003_ac_002_first_group_wins`、`test_003_ac_013_teammate_sees_own_group_submitted`、`test_003_ac_018_other_groups_submissions_do_not_change_the_sheet` |
| 5 | 第二組送出前第 1 題仍為「未作答」；送出成功且訊息與第一組相同；老師總覽依序列出兩組 | AC-029、AC-030 | 通過：第一組送出第 3 題後，第二組作答表第 3 題仍為「未作答」、頁面沒有出現「第一組」；第二組在畫面上送出，顯示「第 3 題：本組已送出，結果於搶答結束後公布」，第 3 題變為「已送出」並停用；老師總覽第 3 題依序為第一組（搶答成功）、第二組 | 通過 | `test_003_ac_029_other_group_can_still_submit_a_won_question`、`test_003_ac_029_winner_and_loser_get_identical_responses`、`test_003_ac_030_teacher_sees_every_submission_in_received_order` |
| 8 | 中途加入的學生只看到本組「未作答／已送出」 | AC-023 | 未重新操作 | 通過 | `test_003_ac_023_late_joiner_sees_only_own_group`、`test_003_ac_023_late_joiner_sees_current_state` |
| 11 | 結束後結果只含搶答成功的作答 | AC-031 | 通過：老師按「結束搶答」並確認後，總覽改為搶答結果表，第 3 題只顯示第一組與其答案，第二組的作答不出現 | 通過 | `test_003_ac_031_results_only_contain_the_winner`、`test_004_writes_only_the_winning_answers`、`test_004_csv_contains_only_the_winning_answers` |

**結論**：開發者於 2026-11-29 親手操作修正後的情境 4、5、8、11，全部通過。其餘情境（1 ~ 3、6、7、9、10、12、13）
的行為不受本次修正影響，未重新人工驗證，由自動化測試涵蓋。
