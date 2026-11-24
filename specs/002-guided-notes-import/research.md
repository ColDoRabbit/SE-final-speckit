# Research：子功能 002 匯入 Guided Notes

本文件記錄 Phase 0 的技術決策。編號接續子功能 001（R-01 ~ R-11），從 R-12 開始，避免兩個子功能的
決策編號混淆。001 的決策（token、錯誤格式、測試策略、圖表驗證等）全部沿用，這裡只寫新增或調整的部分。

## R-12 Google 存取套件：`google-auth` ＋ 直接呼叫 REST API

**決定**：

- 執行期新增 `google-auth`（服務帳戶憑證、自動更新存取權杖）與 `requests`（`google-auth` 的
  `AuthorizedSession` 需要）。不使用 `google-api-python-client` 或 `gspread`。
- 以 `google.oauth2.service_account.Credentials.from_service_account_file(path, scopes=...)` 載入
  憑證，以 `google.auth.transport.requests.AuthorizedSession` 呼叫下列 3 個 REST 端點：

| 用途 | 端點 | 取得的資料 |
|------|------|------------|
| 工作表清單、合併儲存格、欄列數 | `GET https://sheets.googleapis.com/v4/spreadsheets/{id}?fields=properties.title,sheets(properties(sheetId,title,index,gridProperties(rowCount,columnCount)),merges)` | `sheets[].properties.sheetId`／`title`／`index`、`gridProperties.rowCount`／`columnCount`、`sheets[].merges[]`（GridRange） |
| 儲存格顯示文字 | `GET https://sheets.googleapis.com/v4/spreadsheets/{id}/values/{range}?valueRenderOption=FORMATTED_VALUE&majorDimension=ROWS` | `values`（二維字串陣列） |
| 系統是否有編輯權限 | `GET https://www.googleapis.com/drive/v3/files/{id}?fields=capabilities(canModifyContent)&supportsAllDrives=true` | `capabilities.canModifyContent` |

- Scopes：`https://www.googleapis.com/auth/spreadsheets`（讀取；之後匯出需要寫入）與
  `https://www.googleapis.com/auth/drive.metadata.readonly`（只讀檔案權限資訊，不讀內容）。
- 同步的 HTTP 呼叫以 `asyncio.to_thread` 包裝，不阻塞事件迴圈。
- **總時限**（2026-11-25 修正）：一次讀取的 3 個請求共用 **10 秒**總時限（SC-001）。每個請求的連線逾時為
  `min(5 秒, 剩餘時間)`、讀取逾時為剩餘時間；讀取中繼資料或內容前已沒有剩餘時間時回 `SHEET_UNAVAILABLE`，
  查詢 Drive 權限前沒有剩餘時間時視為沒有編輯權限（不阻擋匯入）。取得存取權杖的請求另設 5 秒逾時
  （`AuthorizedSession` 的 `refresh_timeout`，預設沒有逾時）。原本每個請求各自 10 秒，最壞要 30 秒才回報錯誤。
  `requests` 的讀取逾時是「兩次收到資料的間隔」而非整個回應的時間，因此這是盡力而為的上限。

**已確認可取得 FR-011 需要的資訊**（2026-11-24 查閱官方 API reference）：

- Sheet 資源有 `merges[]`（GridRange，「The ranges that are merged together.」）與
  `properties.gridProperties.columnCount`／`rowCount`；SheetProperties 有 `sheetId`、`title`、`index`。
- GridRange 為 0 起算、半開區間 `[start, end)`；**缺少的索引代表該側無界**。轉成系統的 `CellRange`
  （1 起算、含頭含尾）時：缺少的 start 視為 0，缺少的 end 視為工作表的 `rowCount`／`columnCount`。
- `FORMATTED_VALUE`：依儲存格格式顯示的文字（試算表的地區設定）。輸出時**省略尾端的空白列與空白欄**。
- 文件沒有明說「只給工作表名稱」時 `values` 從第 1 列開始，因此一律請求明確範圍
  `'工作表名稱'!A1:{最後一欄}{rowCount}`（名稱中的 `'` 改為 `''`），保證 `values[0]` 是第 1 列、
  `values[r][c]` 對應第 r+1 列第 c+1 欄。
- Drive `capabilities.canModifyContent`：目前身分（服務帳戶）能否修改檔案內容。比 `canEdit` 更精確地
  對應「能否寫回答案」。

**理由**：

- 只需要 3 個唯讀呼叫，直接呼叫 REST 讓請求與回應格式一目了然，假的 gateway 也容易模擬。
- `gspread` 沒有直接提供合併儲存格與 Drive 權限，最後仍要自己呼叫原始 API；`google-api-python-client`
  需要下載 discovery 文件、體積大，且缺少型別資訊。
- `google-auth` 是 Google 官方套件，負責權杖更新，不必自己處理 JWT。

**考慮過的替代方案**：

- `gspread`：讀值方便，但合併儲存格要另外解析中繼資料，Drive 權限要另外呼叫。
- `google-api-python-client`：功能完整但笨重，`mypy --strict` 需要額外的 stub 套件。
- `spreadsheets.get` 加 `includeGridData=true` 一次取回所有資料：回應含大量格式資訊，且仍需先知道
  工作表名稱才能指定範圍。

## R-13 憑證設定與服務帳戶 email（憲章原則 II、FR-005）

**決定**：

- `Settings` 新增 `google_service_account_file: Path | None`，對應 `.env` 的
  `GOOGLE_SERVICE_ACCOUNT_FILE`。`.env.example` 加上同名變數與明顯的假路徑（指向專案外，例如
  `C:/path/outside/repo/YOUR_SERVICE_ACCOUNT_KEY.json`，憲章原則 II）。
- 憲章要求憑證檔放在**專案外**；另在 `.gitignore` 加上 `*service-account*.json` 與
  `credentials*.json` 作為防呆。
- 憑證在**第一次匯入時**才載入（lazy），伺服器在沒有設定 Google 的情況下仍可正常啟動與使用 001 的
  功能。變數未設定、檔案不存在或不是有效的服務帳戶 JSON 時，回傳 `GOOGLE_NOT_CONFIGURED`
  （「系統尚未設定 Google 存取憑證」，AC-017）。
- 伺服器啟動時若 `GOOGLE_SERVICE_ACCOUNT_FILE` 未設定或檔案不存在，以 `logging.warning` 記錄一行繁體中文
  提示「未設定 Google 服務帳戶金鑰（GOOGLE_SERVICE_ACCOUNT_FILE），匯入題目功能停用」，不輸出路徑或檔案內容；
  啟動時不解析金鑰（解析仍在第一次匯入時進行）。這符合憲章原則 II「啟動時缺少機敏設定要顯示清楚的錯誤並
  停止相關功能」：伺服器照常提供 001 的功能，只停用匯入。
- 服務帳戶 email 從憑證檔讀出（`Credentials.service_account_email`，即 JSON 的 `client_email`），
  `GoogleSheetsGateway.service_account_email()` 提供給錯誤訊息與「需要編輯權限」提醒。
- 憑證內容、私鑰與存取權杖不得寫入 log、錯誤訊息或回應；錯誤訊息只出現服務帳戶 email（不是機密）。
  `GOOGLE_NOT_CONFIGURED` 的訊息也不顯示憑證檔路徑。

**理由**：沿用 001 R-06 的 `.env`／`pydantic-settings` 做法；lazy 載入讓沒有 Google 設定的開發者與
自動化測試不受影響。

## R-14 `GuidedNotesGateway` 介面與假的 gateway（憲章原則 III、FR-011）

**決定**：

- 在 001 預留的 `integrations/` 套件定義 `GuidedNotesGateway`（`typing.Protocol`）：

| 方法 | 用途 |
|------|------|
| `async fetch_worksheet(sheet_url: SheetUrl) -> WorksheetSnapshot` | 讀取網址所指工作表的顯示文字、合併儲存格、總欄數與編輯權限（本子功能） |
| `service_account_email() -> str` | 錯誤訊息與提醒中要顯示的分享對象（本子功能） |
| `async write_cells(source: SheetSource, writes: list[CellWrite]) -> None` | **預留給匯出子功能**：把文字寫入指定儲存格 |

- `GoogleSheetsGateway`（`integrations/google_sheets_gateway.py`）實作 R-12 的呼叫，並把 Google 的
  回應轉成與 Google 無關的 domain 物件：`SheetGrid`（顯示文字、`CellRange` 清單、總欄數）與
  `SheetSource`。`write_cells` 以 `values:batchUpdate`（`valueInputOption=RAW`）實作，本子功能只以
  模擬的 HTTP session 做單元測試，不在畫面上使用。
- 測試用的 `FakeGuidedNotesGateway`（`tests/support/fake_guided_notes_gateway.py`）：
  - 以 `(sheetId, 工作表名稱, SheetGrid)` 的清單描述一份模擬試算表；清單順序即工作表順序，第一個為
    「第一個工作表」（可有多個工作表，用來測 FR-006 依 gid 選擇與預設第一個）。
  - 可設定 `writable`、要拋出的錯誤（`SHEET_NOT_FOUND` 等），以及讀取期間要執行的回呼（用來在
    「讀取中」結束活動，測 AC-023）。
  - `write_cells` 把寫入記錄在清單中，供之後匯出子功能的測試使用。
- 測試資料以 `tests/support/guided_notes_builder.py` 產生：給定題目定義（單題／題組、子填空數、
  合併方式），輸出 `SheetGrid`，並可指定平移列數／欄數、欄位順序、插入其他欄位與空白列，產生
  AC-003、AC-009 與 SC-002 需要的變形學習單。
- `create_app(settings, clock, guided_notes_gateway=None)` 新增可注入 gateway 的參數；未注入時建立
  `GoogleSheetsGateway(settings)`。

**理由**：介面隔離讓解析、服務與 API 測試完全不連線 Google、不需要真實憑證（憲章原則 III）；
假的 gateway 直接提供合併儲存格與欄數，讓 FR-011 的各種情況都能測試。

## R-15 解析器為純函式（憲章原則 V、FR-008 ~ FR-013）

**決定**：`GuidedNotesParser.parse(grid: SheetGrid) -> list[Question]` 不 import 任何 Google 或網路
相關模組，只依賴 domain 物件。步驟：

1. `_locate_header`：由上而下找第一個同時有「題號」「題目」「作答」（去除前後空白、完全相等）的列；
   找不到時 `HEADER_NOT_FOUND`，`details` 列出缺少的標題（以「同一列中出現最多標題的列」為準）。
題號與標籤在比對前先做 Unicode NFKC 正規化：全形數字、括號、句點轉為半形，中文字不受影響
（2026-11-25 補充，spec Clarifications）。

2. `_find_question_rows`：標題列下方「題號」欄去除空白後符合 `^([1-9][0-9]*)(\.0+)?$` 的列為起點列，
   題號為第一個群組的整數（「1.0」「3.00」視為 1、3；儲存格套用數字格式時 `FORMATTED_VALUE` 可能顯示小數）；
   「3.5」「0」「-1」不符合。每題範圍到下一個起點列的前一列，最後一題到 `grid.row_count()`。沒有起點列時
   `NO_QUESTIONS`。
3. `_check_duplicate_numbers`：同一題號出現在多個起點列時 `DUPLICATE_QUESTION_NUMBER`，`details`
   每個重複題號一筆（例如「題號 3：第 8、15 列」）。題號儲存格未合併、且題組每一列都填同一題號時同樣報錯，
   錯誤訊息提示只保留第一列的題號或合併儲存格（spec 邊界情況）；不自動把連續相同題號合併成一題，避免
   把真正重複的題號誤判為題組。
4. `_build_question`：範圍內每列的「作答」欄以 `_parse_blank_label` 判斷是否以 `（n）` 或 `(n)` 開頭
   （正規表示式 `^[（(]\s*([1-9][0-9]*)\s*[）)]`，全形與半形可混用）。沒有標籤為單題；標籤必須依列由上而下
   為 1, 2, …, n，否則 `INVALID_BLANK_LABELS`。
5. `_resolve_answer_cell`（FR-011）：
   - 單題：`(起點列, 作答欄)`；該格屬於合併範圍時取範圍左上角。
   - 題組：右格 `(標籤列, 作答欄 + 1)`；若標籤格與右格屬於同一個 `CellRange`，或
     `作答欄 + 1 > grid.sheet_column_count`，改用標籤格本身並標記 `uses_fallback=True`。右格有內容不影響。
- 題號不連續不是解析錯誤：`QuestionSet.missing_numbers()` 計算 1 到最大題號之間缺少的題號（FR-012）。
- 多個錯誤同時存在時，依上面的順序回報第一類錯誤；同一類的所有項目一起列在 `details`。

**理由**：純函式可用模擬的 `SheetGrid` 窮舉邊界情況；所有位置都由標題列與題號推導，沒有寫死任何
儲存格（憲章原則 V；AC-003、AC-009 即為原則 V 要求的測試）。

## R-16 試算表網址與工作表選擇（FR-004、FR-006）

**決定**：

- `SheetUrl.parse(url)` 只接受 `https://docs.google.com/spreadsheets/d/{id}/...`，`{id}` 為
  `[A-Za-z0-9_-]{20,}`（排除發佈到網路的 `/d/e/...` 連結，API 無法讀取）。工作表識別 `gid` 可在
  `#gid=`、`?gid=` 或 `&gid=` 中；有多個時以 `#` 後面的為準。不符時 `INVALID_SHEET_URL`，`details` 提供
  正確網址的樣子。
- 有 `gid` 時讀 `sheetId == gid` 的工作表，找不到時 `WORKSHEET_NOT_FOUND`（AC-031）。沒有 `gid` 時讀
  `index == 0` 的工作表（AC-030）。只讀這一個工作表（FR-006）。
- `SheetSource` 保存原始網址、試算表 id、試算表名稱、工作表 id 與名稱，供清單顯示與之後匯出。

## R-17 錯誤對應與 HTTP 狀態（憲章原則 I、FR-005）

**決定**：沿用 001 的 `DomainError.of(code, details)`：`message` 與 HTTP 狀態由錯誤碼決定，因情況而異的
內容（缺少的標題、題號、分享對象 email）放在 `details`。Google 回應的對應：

| Google 回應 | 錯誤碼 |
|-------------|--------|
| 憑證未設定、檔案不存在或格式錯誤 | `GOOGLE_NOT_CONFIGURED`（503） |
| Sheets 404 | `SHEET_NOT_FOUND`（422） |
| Sheets 400（例如網址指向上傳到雲端硬碟、尚未轉成 Google 試算表的 Excel 檔） | `SHEET_NOT_FOUND`（422），`details` 說明要先「儲存為 Google 試算表」 |
| Sheets 403 | `SHEET_ACCESS_DENIED`（422），`details` 列出服務帳戶 email 與「檢視者」權限 |
| 逾時、連線失敗、429、5xx | `SHEET_UNAVAILABLE`（502） |
| 讀取成功但 Drive 權限查詢失敗 | 視為 `writable=False`（不阻擋匯入，只顯示提醒） |

- 老師可自行修正的問題（網址、分享、格式）一律回 **422**，不使用 403，避免與 001「權限不足」
  （角色錯誤）混淆。`ACTIVITY_NOT_PREPARING`、`NO_CURRENT_ACTIVITY`、`ACTIVITY_CHANGED` 回 409。
- 新增 `ACTIVITY_CHANGED`：讀取期間活動已改變或不在「準備中」（AC-023），訊息與「活動已開始」區分。
- 完整錯誤碼表見 [contracts/http-api.md](./contracts/http-api.md)。

## R-18 匯入流程與併發（FR-002、FR-014、FR-016）

**決定**：

- `QuestionImportService.import_questions(session, sheet_url)`：
  1. `_require_preparing_activity()`：沒有目前活動 → `NO_CURRENT_ACTIVITY`；不是 PREPARING →
     `ACTIVITY_NOT_PREPARING`。記下 `activity_id`。
  2. `SheetUrl.parse` → `await gateway.fetch_worksheet` → `parser.parse`。
  3. 重新取得目前活動，`activity_id` 不同或狀態不是 PREPARING → `ACTIVITY_CHANGED`，丟棄結果。
  4. 建立 `QuestionSet`（`imported_at = clock.now()`），`QuestionRepository.save` 整份取代。
- 任何一步失敗都不會呼叫 `save`，原題目清單不變（FR-014）。`save` 是單一 dict 指派，不會有部分更新。
- 不限制同一活動的同時匯入（FR-017 已於 2026-11-24 移除）：兩個匯入都完成時，最後完成的整份取代
  前一份；每份都是完整的單一學習單。
- `QuestionRepository` 以 `activity_id` 為鍵，新活動自然沒有題目（FR-016，AC-018）；舊活動的題目保留在
  記憶體但不顯示（伺服器重新啟動後清空）。
- 本子功能不新增 WebSocket 事件；學生端收不到任何題目資訊（FR-003）。老師畫面在載入時以 GET 取得清單
  （FR-019）。

## R-19 前端：`QuestionImportPanel`

**決定**：

- `static/js/question_import_panel.js`：網址輸入、「匯入」按鈕（送出期間停用並顯示「匯入中…」）、
  題目清單表格（題號、題型、子填空數、替代位置標示）、總題數、工作表名稱、缺少題號提醒、
  需要編輯權限提醒。
- 顯示邏輯放在 `view_state.js` 的純函式 `questionPanelState(activity, questionSet)`（是否可匯入、
  要顯示哪些提醒），以 `node --test` 測試；面板只負責 DOM。
- `TeacherConsoleView` 在目前活動為 PREPARING 時顯示匯入區；活動進行中仍顯示清單但停用匯入；
  建立新活動後重新載入清單（顯示「尚未匯入題目」）。

## R-20 測試命名與圖表驗證擴充（憲章原則 III、VI、VIII）

**決定**：

- 002 的測試檔與測試函式都加上 `002` 前綴，避免與 001 的 `test_ac_001_*` 撞名：
  `tests/integration/test_002_us1_import.py`、函式 `test_002_ac_003_shifted_table_same_result` 等。
- `scripts/verify_diagrams.py` 擴充為多份圖表：
  - 可讀取多份類別圖、組件圖與 plan 的「圖表與程式對應」表；同名類別合併成員（002 的 `<<001>>` 元素只是
    引用，`<<001 擴充>>` 只列新增成員）。
  - **分兩階段啟用**：預設要檢查的子功能以 `ACTIVE_FEATURES` 指定。Setup 階段（tasks T005）只有
    `("001",)`，因為 002 的程式要到各 Phase 完成後才存在，若一開始就檢查 002，`test_current_code_matches_diagrams`
    會讓每個 Phase 關卡都失敗；Polish 階段（tasks T049）改為 `("001", "002")`。
  - **參考圖**（實作 Phase 2 時補充）：尚未啟用的子功能的類別圖（例如 T049 前的 `002-class.puml`）只用於
    「程式 → 類別圖」方向。002 的類別在各 Phase 逐步出現時，必須已記載在 002 的類別圖中，否則仍會回報；
    但 002 圖中尚未實作的元素在 T049 之前不要求存在。若沒有這條規則，Phase 2 新增的 domain 類別會因為
    不在 001 圖中而讓關卡失敗。
  - 組件名稱去除 `<<…>>` 標記後再比對。
  - `CHECKED_PACKAGES` 加入 `integrations`。
  - 命令列參數 `--class-diagram`、`--component-diagram`、`--plan` 改為可重複，001 既有的
    `tests/unit/test_verify_diagrams.py` 不需修改即可通過。
- `python -m pytest` 仍是單一測試指令；T049 之後
  `tests/unit/test_verify_diagrams.py::test_current_code_matches_diagrams` 同時驗證 001 與 002 的圖表。

## R-21 前端檔案的快取（2026-11-25 補充）

**問題**：Phase 4 預覽時，瀏覽器沿用快取中的舊版 `view_state.js`，新的 `question_import_panel.js` 匯入其中
不存在的函式，整個老師頁面的 JavaScript 無法載入（建立活動表單變成瀏覽器原生送出，HTTP 405）。原因是
`StaticFiles` 只送 `ETag`／`Last-Modified`，沒有 `Cache-Control`，瀏覽器可依經驗法則直接使用快取。

**決定**：`create_app` 加上 HTTP middleware，對 `/static/*` 與頁面（`/`、`/teacher`、`/student`）回應加上
`Cache-Control: no-cache`：瀏覽器每次使用前都先向伺服器確認，檔案沒變時回 304、不重新下載。API 回應不受影響。

**理由**：本機只有一位老師與數十名學生，每次多一個條件式請求的成本可忽略；比在檔名加版本號（需要建置
步驟）簡單，且與 001 R-09「不使用前端建置工具」一致。

**考慮過的替代方案**：檔名加雜湊或 `?v=` 版本參數——ES module 之間的 `import` 路徑也要一起改，需要建置工具。

