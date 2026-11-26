# Research：子功能 004 匯出搶答結果

本文件記錄 Phase 0 的技術決策。編號接續 003（R-22 ~ R-30），從 R-31 開始。001～003 的 token、錯誤格式、
單一事件迴圈、記憶體儲存、測試、快取與圖表規則全部沿用。

## R-31 寫回的完整對應與副作用邊界

**決定**：`ResultExportService` 先取得同一 `activity_id` 的 `QuestionSet` 與 `BuzzBoard.results()`，再以
`(question_number, blank_label)` 建立唯一對應。必須先完成所有驗證，才可呼叫一次
`GuidedNotesGateway.write_cells(source, writes)`。

驗證內容：

1. 題目集與結果的題號集合、順序與題型一致，題號不重複。
2. 每題的 `Question.blanks` 與 `QuestionResult.question.blank_labels` 完整且唯一對應。
3. 有 winner 時，`winner.question_number`、`winner.activity_id` 正確；答案 label 與 blanks 完整且唯一對應。
4. 同一個 `CellPosition` 不可對應到兩個答案；即使文字相同也視為資料不一致。
5. winner 為 `None` 時不建立任何 `CellWrite`；所有題都未搶答時，以空 writes 成功完成，不呼叫外部請求。

任一驗證失敗回 409 `EXPORT_DATA_MISMATCH`，`details` 只指出題號／標籤與修正方式，不暴露內部堆疊。這能保證
程式不因部分驗證完成就部分寫入；Google 端由既有 `values:batchUpdate` 一次送出全部 writes。

**替代方案**：邊走訪邊逐格寫入——前段成功、後段失敗時會留下半套答案，違反 FR-004，拒絕。

## R-32 每次實際寫入與寫入專用錯誤

**決定**：`QuestionSet.writable` 只代表匯入當時的提示，`export_to_sheet` 不讀它來阻擋。每次匯出都先完成資料驗證，
再實際呼叫 `write_cells`；老師授予編輯者後可直接重試。

`GoogleSheetsGateway` 依 `writing=True` 分流：

| 情況 | 錯誤碼 | HTTP | 說明 |
|------|--------|------|------|
| Google 回 403 | `SHEET_WRITE_DENIED` | 422 | details 含應設為編輯者的服務帳戶 |
| 連線、逾時或 Google 5xx | `SHEET_WRITE_UNAVAILABLE` | 502 | 稍後重試，不回報成功 |
| 401／憑證 refresh 失敗 | `GOOGLE_NOT_CONFIGURED` | 503 | 沿用既有設定錯誤 |
| 400／404 | `SHEET_NOT_FOUND` | 422 | 原試算表／工作表已失效，建立新活動並重新匯入 |

讀取仍維持 002 的 `SHEET_ACCESS_DENIED`／`SHEET_UNAVAILABLE`，不改變舊契約。log 只記「寫入」與狀態／例外類型。

**替代方案**：匯出前再呼叫 Drive capabilities——權限可能在檢查後、寫入前改變，且多一次網路請求；實際寫入才是
權威結果，拒絕。

## R-33 CSV 格式、順序與編碼

**決定**：`ResultCsvBuilder` 使用 `io.StringIO(newline="")` 與標準函式庫 `csv.writer(lineterminator="\r\n")`。
欄位固定為 `題號`、`搶答成功組別`、`答案`，依 `QuestionSet.questions` 順序每題一列：

- 單題：答案欄只有答案文字。
- 題組：依 `Question.blanks` 的 label 順序組成 `（1）答案；（2）答案`。
- 未搶答：組別與答案為空字串。
- controller 以 `content.encode("utf-8-sig")` 回傳，讓 Excel 類軟體辨識 UTF-8；`csv.writer` 處理逗號、雙引號與換行。

CSV 也使用 R-31 的 `export_context` 完整驗證，因此不會下載題號／label 對不上的檔案。檔名為
`buzz-results-{join_code}.csv`；活動代碼只有數字，可安全放入 header。

**公式注入防護（code review #3 後補充）**：組別與答案欄位以 `=`、`+`、`-`、`@`、Tab（`\t`）、CR（`\r`）或 `'`
開頭時，`neutralize_formula` 在前面加上一個 `'`，其餘欄位原樣輸出；題號欄是整數，不需處理。

- **理由**：答案由學生輸入，老師以 Excel 等軟體開啟 CSV 時，`=HYPERLINK(...)`、`=cmd|...` 之類的內容會被當成公式
  執行或顯示可點擊的惡意連結（OWASP「CSV Injection」）。前置 `'` 會讓這類內容以文字顯示。
- **`'` 也列入觸發字元**：讓還原規則固定為「去掉開頭的一個 `'`」。若不處理 `'` 開頭的原始答案，`'=x` 與 `=x`
  輸出後會相同，無法分辨。
- **影響**：`-5` 這類以負號開頭的答案會顯示為 `'-5`；這是 CSV 公式注入防護的常見取捨，答案文字不會遺失。
- **寫回 Google 不處理**：R-32 的 `values:batchUpdate` 使用 `valueInputOption: RAW`，Google 不會解析公式，
  因此試算表中的答案保持原樣，不加前綴。
- 單元測試以 `csv.reader` 讀回後去掉開頭的 `'`，確認含逗號、雙引號、換行與各觸發字元的答案都能還原。

**替代方案**：手動用逗號串接——答案含逗號、引號或換行時欄位會錯位，拒絕。JSON——不符合課程要求的 CSV，拒絕。
刪除或替換觸發字元——會改變學生答案且無法還原，拒絕。以 Tab 等字元取代 `'` 作前綴——部分軟體仍會解析，
且還原規則較不直觀，拒絕。

## R-34 HTTP 契約與受保護下載

**決定**：新增：

- `POST /api/teacher/buzz/results/export`：寫回原試算表，200 回 `{summary: ...}`。
- `GET /api/teacher/buzz/results.csv`：回 `text/csv; charset=utf-8` 與 attachment header。

兩者都使用 `TeacherSession`，並在服務中再次依當下 repository 狀態確認最新活動已結束且 `started_at` 不為空。
普通 `<a href>` 無法附帶目前架構使用的 Bearer token，因此 `api_client.js` 新增 `download(path)`：以 `fetch` 帶 token，
成功時取得 blob 與 `Content-Disposition` 檔名，再建立暫時 object URL 觸發下載；錯誤 JSON 仍整理成統一 error。

**替代方案**：把 token 放 query string——會進入網址、瀏覽器歷史與 log，違反憲章 II，拒絕。公開 CSV URL——學生可
繞過 UI 下載，違反 FR-009，拒絕。

## R-35 前端確認、狀態與重試

**決定**：`ResultExportPanel` 只在 `results_available === true` 顯示兩個操作。寫回流程：

1. 顯示固定 `window.confirm`，明確說明會修改原試算表、重複寫回覆寫同位置、版面改動應建立新活動重新匯入。
2. 取消立即 return，不呼叫 request（AC-008）。
3. 確認後停用寫回按鈕並顯示處理中，避免同一分頁重複點擊；完成／失敗後恢復。
4. 成功顯示「成功題數、儲存格數、試算表／工作表」；失敗顯示 server 的 message/details，保留重試按鈕。

下載按鈕在請求期間停用，錯誤顯示於同一面板。按鈕可見性只改善操作；權限與階段仍由 server 每次判斷。

## R-36 測試與圖表啟用

**決定**：

- 測試命名以 `004` 與 AC 編號開頭；每條 AC 至少一個測試。
- `FakeGuidedNotesGateway` 新增 `write_fail_with` 與 `write_count`；失敗時不加入 `writes`，可直接斷言無副作用。
- 服務單元測試覆蓋題號不一致、label 缺少／重複、答案不足、cell 重複、未搶答、重複匯出與 stale writable。
- CSV 測試以 Python `csv.reader` 重新解析含逗號、雙引號與換行的答案，不能只比對字串。
- 前端純函式測試確認活動階段與確認取消；面板測試 stub `window.confirm`、request、download。
- `scripts/verify_diagrams.py` 的 `ACTIVE_FEATURES` 在 Polish 階段才加入 `"004"`；實作中 004 圖為藍圖，完成後啟用
  類別圖與 source 雙向檢查。所有 PNG 重新產生並維持小於 4096 px。

**基準**：開始 004 前完整測試為 610 passed；每個實作 Phase 都跑完整套件，避免回歸 001～003。
