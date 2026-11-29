# 課堂搶答系統

國立中央大學軟體工程期末專題。只在本機執行的課堂搶答系統，以 GitHub Spec Kit 的規格驅動流程開發。

目前完成四個子功能。

**子功能 001：使用者角色與組別**

- 老師以通行碼進入，建立活動（2 ~ 20 個組別），取得 6 位數活動代碼。同一時間只有一個活動，
  建立新活動前必須確認結束目前的活動。
- 學生輸入活動代碼、選擇組別、填寫暱稱（1 ~ 20 字）加入；可以離開活動，準備階段可以換組。
- 老師畫面即時顯示各組在線人數與暱稱；學生分頁超過 30 秒沒有回應即視為離線。
- 活動結束時，伺服器立即通知所有學生。
- 每個瀏覽器分頁是獨立的身分，可以在同一台電腦開多個分頁模擬老師與學生。

**子功能 002：匯入 Guided Notes**

- 老師在「準備中」的活動貼上 Google 試算表網址，系統直接讀取線上的學習單（不需下載檔案），
  依「題號」「題目」「作答」標題列與題號找出每一題，匯入題號、單題／題組與子填空數。
- 讀取網址所指的工作表；網址沒有指定工作表時讀第一個工作表。重新匯入會整份取代先前的題目。
- 老師畫面顯示題目清單；只有檢視權限、題號不連續、答案需接在標籤後面寫入時會提醒。
- 系統記錄每個填空在試算表中的位置，供之後的匯出子功能把答案寫回。學生看不到任何題目資訊。

**子功能 003：搶答流程與即時同步**

- 老師匯入題目後按「開始搶答」，所有題目同時開放；按「結束搶答」並確認後，學生就不能再送出。
  一場活動只能開始與結束一次，要再搶答請建立新活動。
- 學生在作答表選題、填寫答案（題組的每個子填空都必須填寫，每格最多 200 字），代表自己的組別送出。
  每組每題只能送出一次，送出後不能修改；已被其他組搶答的題目仍可送出。每題由伺服器**最先收到**的
  組別搶答成功，送出後學生只會看到「本組已送出，結果於搶答結束後公布」。
- 搶答進行中，學生只看得到本組每一題「未作答／已送出」，**看不到其他組的作答狀況與任何答案**
  （包括本組的答案；2026-11-29 需求修正）；老師畫面即時依收到順序列出每題所有組的作答，第一筆標示搶答成功。
- 結束後，學生與老師的畫面切換為搶答結果，只含每題搶答成功的組別與答案；老師在建立新活動前都看得到結果。
- 階段切換與作答狀況以 WebSocket 即時同步；重新整理或重新連線後畫面依伺服器目前的狀態還原。

**子功能 004：匯出搶答結果**

- 搶答結束後，老師可以確認後把成功答案寫回原 Guided Notes 的匯入時位置；單題寫一格、題組逐格寫入，
  未搶答題目不會改動。重複寫回會覆寫相同位置，不會新增列或工作表。
- 寫回當下服務帳戶必須是試算表「編輯者」。若匯入後才授權，無須重新匯入即可重試。
- 老師也可下載 UTF-8 CSV；每題一列，包含題號、搶答成功組別與答案，未搶答題留空。
- 寫回依賴匯入時記錄的位置。若匯入後曾插入／刪除列欄、移動題目或更換工作表，請建立新活動、重新匯入後再搶答。

所有資料只存在伺服器記憶體中，伺服器重新啟動後清空。

規格、設計與驗證文件位於 [specs/001-user-roles-groups/](specs/001-user-roles-groups/)、
[specs/002-guided-notes-import/](specs/002-guided-notes-import/)、
[specs/003-buzz-realtime-sync/](specs/003-buzz-realtime-sync/)、
[specs/004-export-buzz-results/](specs/004-export-buzz-results/)，設計圖位於 [diagrams/](diagrams/)。

## 先決條件

| 項目 | 版本 | 用途 |
|------|------|------|
| Python | 3.11 以上 | 後端（FastAPI） |
| Node.js | 22.12 以上，不需安裝任何套件 | 前端純邏輯測試（`node --test`），由 pytest 一併執行 |
| Java | 任一可執行 `plantuml.jar` 的版本 | 產生圖表 PNG |
| `plantuml.jar` | v1.2026.10 | 從 [PlantUML 官方 GitHub Releases](https://github.com/plantuml/plantuml/releases) 下載後放在 repo 根目錄；已列入 `.gitignore`，不進版控 |
| 瀏覽器 | 支援 `sessionStorage`、`BroadcastChannel`、WebSocket 的新版瀏覽器 | 前端 |

圖表使用 PlantUML 內建的 smetana／ELK 版面引擎，不需要安裝 Graphviz。

主要 Python 套件（版本見 `pyproject.toml`，由 `pip install -e ".[dev]"` 安裝）：

| 套件 | 用途 |
|------|------|
| `fastapi`、`uvicorn[standard]`、`pydantic-settings` | 網頁伺服器、WebSocket、讀取 `.env` |
| `google-auth`（>= 2.30）、`requests`（>= 2.32） | 子功能 002：以服務帳戶讀寫 Google 試算表 |
| `pytest`、`httpx`、`ruff`、`mypy`、`types-requests` | 開發與測試 |

## 安裝

以下指令都在 repo 根目錄的 PowerShell 執行。

```powershell
python -m venv .venv
```

```powershell
.\.venv\Scripts\Activate.ps1
```

```powershell
python -m pip install -e ".[dev]"
```

```powershell
Copy-Item .env.example .env
```

接著編輯 `.env`，把 `TEACHER_PASSCODE` 改成自己的老師通行碼。

`.env` 已列入 `.gitignore`，不得提交；repo 只提供 `.env.example` 範本（憲章原則 II）。

### Google 服務帳戶（匯入題目才需要）

匯入題目時，系統以專用的 Google 服務帳戶讀取老師的試算表。沒有設定時其他功能照常使用，
只有匯入會顯示「系統尚未設定 Google 存取憑證」，伺服器啟動時也會在 log 提示。

1. 在 Google Cloud Console 建立專案，啟用 **Google Sheets API** 與 **Google Drive API**。
2. 建立服務帳戶並下載 JSON 金鑰。**金鑰檔必須放在專案資料夾以外，不得進版控、不得貼到任何文件或
   commit 中**（憲章原則 II）。`.gitignore` 另有 `*service-account*.json`、`credentials*.json` 防呆。
3. 在 `.env` 設定金鑰檔路徑：`GOOGLE_SERVICE_ACCOUNT_FILE=C:/path/outside/repo/你的金鑰.json`。
4. 老師把學習單「共用」給金鑰檔中的 `client_email`：只匯入時給「檢視者」，之後匯出答案時給「編輯者」。

詳細步驟與驗證情境見 [specs/002-guided-notes-import/quickstart.md](specs/002-guided-notes-import/quickstart.md)。

## 啟動

```powershell
python -m quiz_app
```

在瀏覽器開啟 <http://127.0.0.1:8000/>。

- 伺服器**只監聽 127.0.0.1**。若 `.env` 的 `APP_HOST` 不是本機位址（`127.0.0.1`、`localhost`、`::1`），
  程式會顯示錯誤並結束。
- 伺服器**必須以單一 worker 執行**。所有資料存在單一行程的記憶體中，`python -m quiz_app` 已固定使用
  單一 worker；請勿改用多個 worker 或多個行程啟動。

## 測試

```powershell
python -m pytest
```

這一個指令會執行全部的後端單元、整合與契約測試，並透過 `tests/frontend/test_node_suite.py` 執行前端的
`node --test` 測試（憲章原則 III）。

測試名稱包含驗收準則編號，可以只執行某一條，例如：

```powershell
python -m pytest -k "ac_022"
```

程式碼品質檢查：

```powershell
ruff check src tests scripts
```

```powershell
mypy
```

## 圖表

設計圖以 PlantUML 撰寫，位於 `diagrams/*.puml`（憲章原則 VIII）。修改 `.puml` 後重新產生 PNG：

```powershell
java -jar plantuml.jar -charset UTF-8 "./diagrams/*.puml"
```

`-charset UTF-8` 不可省略，否則 Windows 會以預設編碼讀取繁體中文而產生亂碼。產生的 PNG 寬高不得超過
4096 px。

檢查圖表與程式是否一致（類別圖雙向比對，組件圖比對檔案）：

```powershell
python scripts/verify_diagrams.py
```

一致時顯示「圖表與程式一致」並以 0 結束；否則列出每一項差異並以 1 結束。

## 手動驗證

以多個瀏覽器分頁模擬老師與學生的操作情境，請見
[specs/001-user-roles-groups/quickstart.md](specs/001-user-roles-groups/quickstart.md)。
匯入 Guided Notes 的情境（需要服務帳戶與一份測試用試算表）請見
[specs/002-guided-notes-import/quickstart.md](specs/002-guided-notes-import/quickstart.md)。
搶答流程的情境（開始、作答、搶答判定、結束與結果）請見
[specs/003-buzz-realtime-sync/quickstart.md](specs/003-buzz-realtime-sync/quickstart.md)。
寫回 Guided Notes 與 CSV 下載情境請見
[specs/004-export-buzz-results/quickstart.md](specs/004-export-buzz-results/quickstart.md)。

自動化測試不需要 Google 帳戶：所有測試都以假的 `GuidedNotesGateway` 提供模擬試算表，不連線 Google。

## 專案結構

```text
src/quiz_app/
├── domain/          # 實體、列舉、錯誤
├── services/        # 業務邏輯（驗證、角色、活動、成員、學習單解析與匯入、搶答）
├── repositories/    # 記憶體儲存
├── realtime/        # WebSocket 端點、推播、在線檢查
├── api/             # HTTP 端點（FastAPI routers）
├── infra/           # 時鐘、設定（讀取 .env）
├── integrations/    # GuidedNotesGateway 介面與 Google Sheets 實作
└── static/          # 前端 HTML、CSS、原生 JavaScript
tests/               # unit、integration、contract、frontend；support/ 為假 gateway、學習單產生器與搶答測試輔助
scripts/             # verify_diagrams.py
diagrams/            # PlantUML 設計圖
specs/               # Spec Kit 規格文件
```
