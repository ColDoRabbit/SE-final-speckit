# Quickstart：子功能 002 匯入 Guided Notes

本文件說明如何設定 Google 服務帳戶、執行測試，並手動驗證主要驗收準則。安裝與啟動方式沿用
[001 quickstart](../001-user-roles-groups/quickstart.md)。資料結構與 API 細節見
[data-model.md](./data-model.md)、[contracts/http-api.md](./contracts/http-api.md)。

## 自動化測試（不需要 Google 帳戶）

所有自動化測試都使用假的 `GuidedNotesGateway` 與模擬的試算表內容，不連線 Google、不需要憑證
（research R-14）。於 repo 根目錄：

```powershell
python -m pip install -e ".[dev]"
```

```powershell
python -m pytest
```

預期：全部通過，包含 001 的測試、002 的單元／整合／契約測試，以及 `test_verify_diagrams.py`
（同時檢查 001 與 002 的圖表，research R-20）。也可以單獨執行圖表檢查：

```powershell
python scripts/verify_diagrams.py
```

預期輸出「圖表與程式一致」。

## 設定 Google 服務帳戶（手動驗證才需要）

1. 在 Google Cloud Console 建立專案，啟用 **Google Sheets API** 與 **Google Drive API**。
2. 建立服務帳戶，新增 JSON 金鑰並下載。**把金鑰檔放在專案資料夾以外**，例如
   `C:\Users\你的帳號\secrets\quiz-app-service-account.json`（憲章原則 II）。
3. 在 `.env` 加上（`.env.example` 有同名變數）：

   ```text
   GOOGLE_SERVICE_ACCOUNT_FILE=C:/Users/你的帳號/secrets/quiz-app-service-account.json
   ```

4. 打開金鑰檔中的 `client_email`（形如 `…@….iam.gserviceaccount.com`），在要匯入的學習單按「共用」，
   分享給這個帳戶：只匯入時給「檢視者」，之後要匯出答案時給「編輯者」。
5. 重新啟動伺服器：

   ```powershell
   python -m quiz_app
   ```

確認金鑰沒有進版控：

```powershell
git status --short
```

輸出中不應出現金鑰檔或 `.env`。

## 手動驗證情境

先以老師身分進入 `http://127.0.0.1:8000/`，建立一個有 2 組以上的活動（狀態為「準備中」）。

| # | 操作 | 預期結果 | 對應 |
|---|------|----------|------|
| 1 | 貼上助教範本（6 題單題）的網址並按「匯入」 | 顯示 6 題，皆為「單題」、子填空數 1，顯示工作表名稱 | AC-001 |
| 2 | 改匯入含 2 個題組（各 2 個子填空）＋2 題單題的學習單 | 只顯示新的 4 題，第 1、2 題為「題組」、子填空數 2 | AC-002、AC-008 |
| 3 | 複製範本，把整個表格往下移 5 列、往右移 2 欄後匯入 | 題目清單與 #1 相同 | AC-003 |
| 4 | 複製範本，把「作答」欄移到「題目」左邊、插入一欄「備註」與幾列空白列後匯入 | 題目清單與 #1 相同 | AC-009 |
| 5 | 輸入 `https://example.com` | 「請輸入 Google 試算表網址。」，題目不變 | AC-004 |
| 6 | 匯入一份沒有分享給服務帳戶的試算表 | 「系統沒有權限讀取這份試算表。」並列出服務帳戶 email | AC-004 |
| 7 | 只分享「檢視者」權限後匯入 | 匯入成功，並提醒「之後匯出答案需要編輯權限」 | AC-016 |
| 8 | 把範本的「作答」標題改成「答案」後匯入 | 格式不符的錯誤，指出找不到「作答」，題目不變 | AC-005、AC-011 |
| 9 | 把兩題的題號都改成 3 後匯入 | 指出題號 3 重複及所在列，題目不變 | AC-027 |
| 10 | 刪掉第 3 題那一列後匯入 | 匯入成功，提醒缺少第 3 題 | AC-028 |
| 11 | 試算表新增第二個工作表（4 題），在第二個分頁複製網址後匯入 | 顯示 4 題，工作表名稱為第二個分頁 | AC-029 |
| 12 | 把題組（1）的儲存格與右邊一格合併後匯入 | 該題標示「答案會接在標籤後面寫入」 | AC-024 |
| 13 | 重新整理管理頁面 | 仍顯示同一份題目清單 | AC-019 |
| 14 | 建立新活動 | 題目清單顯示「尚未匯入題目」 | AC-018 |
| 15 | 開另一個分頁以學生身分進入，在瀏覽器主控台以學生 token 呼叫 `GET /api/teacher/questions` | 403「權限不足。」，回應不含題目資訊 | AC-014 |
| 16 | 把 `.env` 的 `GOOGLE_SERVICE_ACCOUNT_FILE` 移除並重新啟動後匯入 | 「系統尚未設定 Google 存取憑證，請聯絡管理者。」 | AC-017 |

活動「進行中」（AC-006）、讀取期間活動被結束（AC-023）與工作表被刪除（AC-031）不易手動重現，由
整合測試以假的 gateway 驗證。
