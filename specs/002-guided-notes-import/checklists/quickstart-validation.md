# Quickstart 手動驗證紀錄：子功能 002 匯入 Guided Notes

**任務**：T050（SC-001 ~ SC-005）
**日期**：2026-11-25
**分支**：`002-guided-notes-import`
**情境來源**：[quickstart.md](../quickstart.md)「手動驗證情境」1 ~ 16

## 驗證方式與目前狀態

| 方式 | 說明 | 狀態 |
|------|------|------|
| 預覽伺服器＋假 gateway | 本機 port 8001 以 `FakeGuidedNotesGateway` 啟動（不連線 Google、不讀任何金鑰），在瀏覽器實際操作老師畫面 | 已執行（2026-11-24 ~ 25，Phase 3、Phase 4） |
| 真實服務帳戶＋真實試算表 | 依 quickstart「設定 Google 服務帳戶」設定金鑰，以真實的 Google 試算表操作 | **已執行，全部通過**（2026-11-25，由開發者以自己的服務帳戶與測試用試算表執行並回報；自動化流程未使用真實憑證，憲章原則 II、III） |

**結論**：畫面流程與伺服器邏輯已以假 gateway 驗證；與 Google 實際連線的情境（1 ~ 4、6 ~ 12、16）與
SC-001 的 10 秒目標，開發者於 2026-11-25 以真實服務帳戶手動執行，回報**全部通過**。開發者的回報為整體
結果，未附各情境的截圖或秒數。

## 逐項紀錄

| # | 情境 | 對應 | 假 gateway 預覽 | 真實 Google | 自動化測試 |
|---|------|------|-----------------|-------------|------------|
| 1 | 匯入助教範本（6 題單題） | AC-001 | 通過：以 6 題單題的工作表匯入，顯示「已匯入 6 題（工作表：第二章）」 | 通過（開發者回報） | `test_002_ac_001_six_singles` |
| 2 | 改匯入 2 題組＋2 單題 | AC-002、AC-008 | 部分：以另一個工作表重新匯入後清單整份換成新內容（題組＋單題），但未使用「2 題組＋2 單題」的工作表 | 通過（開發者回報） | `test_002_ac_002_groups_and_singles`、`test_002_ac_008_reimport_replaces` |
| 3 | 表格平移 5 列 2 欄 | AC-003 | 未在畫面操作 | 通過（開發者回報） | `test_002_ac_003_shifted_table_same_result`（解析器、API、位置各一） |
| 4 | 作答欄移到題目欄左邊、插入欄與空白列 | AC-009 | 未在畫面操作 | 通過（開發者回報） | `test_002_ac_009_reordered_columns_same_result`、`test_positions_with_reordered_columns` |
| 5 | 輸入 `https://example.com` | AC-004 | 通過：「請輸入 Google 試算表網址。」並列出正確網址的樣子 | 不需要（不連線） | `test_002_ac_004_invalid_url` |
| 6 | 未分享給服務帳戶 | AC-004 | 不適用（假 gateway） | 通過（開發者回報） | `test_002_ac_004_no_permission`、`test_403_lists_service_account` |
| 7 | 只分享「檢視者」 | AC-016 | 通過（模擬只能檢視）：提醒「之後匯出答案需要編輯權限」並列出服務帳戶 | 通過（開發者回報） | `test_002_ac_016_view_only_succeeds_with_reminder_data` |
| 8 | 「作答」改成「答案」 | AC-005、AC-011 | 未在畫面操作 | 通過（開發者回報） | `test_002_ac_005_header_not_found`、`test_002_ac_011_format_error_keeps_questions` |
| 9 | 兩題題號都是 3 | AC-027 | 未在畫面操作 | 通過（開發者回報） | `test_002_ac_027_duplicate_numbers` |
| 10 | 刪掉第 3 題 | AC-028 | 通過（模擬缺第 3 題）：提醒「學習單缺少第 3 題」 | 通過（開發者回報） | `test_002_ac_028_gap_in_numbers`、`test_002_ac_028_missing_numbers_in_list` |
| 11 | 以第二個工作表的網址匯入 | AC-029 | 通過：`#gid=987` 顯示第二個工作表 | 通過（開發者回報） | `test_002_ac_029_reads_worksheet_in_url` |
| 12 | 題組（1）與右格合併 | AC-024 | 通過：該題標示「答案會接在標籤後面寫入」 | 通過（開發者回報） | `test_002_ac_024_*`（清單與位置各一） |
| 13 | 重新整理管理頁面 | AC-019 | 通過：清單、提醒與工作表名稱都保留 | 不需要 | `test_002_ac_019_list_survives_reload` |
| 14 | 建立新活動 | AC-018 | 通過：顯示「尚未匯入題目」 | 不需要 | `test_002_ac_018_*`（API 與服務各一） |
| 15 | 學生 token 呼叫 `GET /api/teacher/questions` | AC-014 | 未在畫面操作 | 不需要 | `test_002_ac_014_*`、`test_sc_005_student_is_always_rejected` |
| 16 | 移除 `GOOGLE_SERVICE_ACCOUNT_FILE` 後匯入 | AC-017 | 不適用（假 gateway） | 通過（開發者回報） | `test_002_ac_017_google_not_configured`（真實 `GoogleSheetsGateway`，未設定金鑰） |

### 無法手動重現的驗收準則

| AC | 原因 | 涵蓋的自動化測試 |
|----|------|------------------|
| AC-006 活動進行中不可匯入 | 開始活動屬於後續子功能，畫面上無法讓活動進入「進行中」 | `test_002_ac_006_in_progress_rejected`、`test_002_ac_006_in_progress_rejected_without_fetch` |
| AC-023 讀取期間活動被結束 | 需要在讀取試算表的數百毫秒內結束活動 | `test_002_ac_023_activity_ended_during_fetch`（服務與 API 各一）、`test_new_activity_created_during_fetch` |
| AC-031 網址所指的工作表已刪除 | 可手動重現，但需真實試算表；假 gateway 以不存在的 gid 模擬 | `test_002_ac_031_worksheet_not_found`、`test_unknown_gid_is_worksheet_not_found` |

## 預覽時發現的問題

- **瀏覽器沿用快取中的舊版 JavaScript**（Phase 4 預覽）：`view_state.js` 新增匯出函式後，瀏覽器仍使用
  快取的舊檔，老師頁面的 JavaScript 全部無法載入，建立活動表單變成瀏覽器原生送出（HTTP 405）。強制重新
  取得檔案後正常。原因是靜態檔沒有快取設定；已於 T054 修正（`Cache-Control: no-cache`，research R-21）。

## 執行真實 Google 驗證時的注意事項

- 金鑰檔放在專案資料夾以外，`git status --short` 不應出現金鑰檔或 `.env`。
- 測試用試算表請另外建立，不要使用含學生資料的正式學習單。
- SC-001：記錄從按下「匯入」到顯示清單的秒數（50 題以內應 ≤ 10 秒）。
