# Quickstart：子功能 004 匯出搶答結果

本文件說明如何測試與手動驗證寫回 Guided Notes 和下載 CSV。安裝、啟動、匯入與搶答流程分別沿用
[001 quickstart](../001-user-roles-groups/quickstart.md)、[002 quickstart](../002-guided-notes-import/quickstart.md)、
[003 quickstart](../003-buzz-realtime-sync/quickstart.md)。

## 自動化測試（不使用真實 Google 憑證）

macOS／Linux：

```bash
source .venv/bin/activate
python -m pytest
python -m ruff check .
python -m mypy src tests scripts
python scripts/verify_diagrams.py
```

Windows PowerShell：

```powershell
.venv\Scripts\Activate.ps1
python -m pytest
python -m ruff check .
python -m mypy src tests scripts
python scripts/verify_diagrams.py
```

只執行 004：

```bash
python -m pytest -k "004"
```

自動測試使用 `FakeGuidedNotesGateway`，會檢查 writes 的位置與文字、無副作用錯誤、重複寫回、stale writable、CSV
重新解析及最多 50 題效能；不會修改任何真實試算表。

## 手動驗證前準備

1. `.env` 已設定 `TEACHER_PASSCODE` 與 repo 外的 `GOOGLE_SERVICE_ACCOUNT_FILE`；不要把通行碼或 JSON 內容貼到文件、
   commit 或終端輸出。
2. 把測試用 Google 試算表先複製一份，分享給畫面提示的服務帳戶，權限設為「編輯者」。
3. 啟動：

   ```bash
   source .venv/bin/activate
   python -m quiz_app
   ```

4. 老師建立至少 2 組活動並匯入複製品；開兩個學生分頁加入不同組別。
5. 準備至少：一題單題、一題含兩個填空的題組、一題不搶答。開始搶答後，第一組搶單題與題組，第三題保留原內容。
6. 老師結束搶答。只有此時才應看到「寫回 Guided Notes」與「下載結果 CSV」。

## 手動驗證情境

| # | 操作 | 預期結果 | 對應 |
|---|------|----------|------|
| 1 | 搶答進行中直接呼叫 POST 寫回 | 409「搶答結束後才能查看結果。」；試算表不變 | AC-005 |
| 2 | 結束後按「寫回」，在確認框按取消 | 沒有網路寫入請求；試算表不變 | AC-008 |
| 3 | 再按「寫回」並確認 | 單題答案寫入匯入時位置；題組兩個答案各在自己的位置；未搶答題原內容不變 | AC-001～AC-003 |
| 4 | 不修改結果，再寫回 3 次 | 每次顯示相同成功題數／儲存格數；沒有新增列、分頁或其他內容 | AC-009、SC-004 |
| 5 | 把服務帳戶改為「檢視者」後寫回 | 顯示應授予「編輯者」及服務帳戶；不顯示成功 | AC-004 |
| 6 | 不重新匯入，改回「編輯者」並重試 | 直接成功，證明沒有依賴匯入時權限快照 | AC-011 |
| 7 | 按「下載結果 CSV」 | 下載 `buzz-results-活動代碼.csv`；每題一列，未搶答列空白，題組為 `（1）…；（2）…` | AC-007 |
| 8 | 以學生 token 直接呼叫兩個老師端點 | 都回 403；不下載、不寫入，也不包含老師專用資料 | AC-006 |

## 版面位置注意事項

寫回使用「匯入當下」保存的位置，不會重新掃描試算表。若匯入後插入／刪除列欄、移動題目或更換工作表，請不要
在舊活動寫回；建立新活動、重新匯入並重新搶答。這是確認對話框必須顯示的提醒。

## 驗證後復原

手動測試應只操作複製的試算表。若需復原，使用 Google 試算表的版本記錄，或直接刪除測試複製品；不要刪除 repo
外的服務帳戶金鑰，後續示範仍會使用。
