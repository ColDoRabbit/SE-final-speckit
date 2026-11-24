# 課堂搶答系統

國立中央大學軟體工程期末專題。只在本機執行的課堂搶答系統，以 GitHub Spec Kit 的規格驅動流程開發。

目前完成**子功能 001：使用者角色與組別**：

- 老師以通行碼進入，建立活動（2 ~ 20 個組別），取得 6 位數活動代碼。同一時間只有一個活動，
  建立新活動前必須確認結束目前的活動。
- 學生輸入活動代碼、選擇組別、填寫暱稱（1 ~ 20 字）加入；可以離開活動，準備階段可以換組。
- 老師畫面即時顯示各組在線人數與暱稱；學生分頁超過 30 秒沒有回應即視為離線。
- 活動結束時，伺服器立即通知所有學生。
- 每個瀏覽器分頁是獨立的身分，可以在同一台電腦開多個分頁模擬老師與學生。

所有資料只存在伺服器記憶體中，伺服器重新啟動後清空。

規格、設計與驗證文件位於 [specs/001-user-roles-groups/](specs/001-user-roles-groups/)，
設計圖位於 [diagrams/](diagrams/)。

## 先決條件

| 項目 | 版本 | 用途 |
|------|------|------|
| Python | 3.11 以上 | 後端（FastAPI） |
| Node.js | 22.12 以上，不需安裝任何套件 | 前端純邏輯測試（`node --test`），由 pytest 一併執行 |
| Java | 任一可執行 `plantuml.jar` 的版本 | 產生圖表 PNG |
| `plantuml.jar` | v1.2026.10 | 從 [PlantUML 官方 GitHub Releases](https://github.com/plantuml/plantuml/releases) 下載後放在 repo 根目錄；已列入 `.gitignore`，不進版控 |
| 瀏覽器 | 支援 `sessionStorage`、`BroadcastChannel`、WebSocket 的新版瀏覽器 | 前端 |

圖表使用 PlantUML 內建的 smetana／ELK 版面引擎，不需要安裝 Graphviz。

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

## 專案結構

```text
src/quiz_app/
├── domain/          # 實體、列舉、錯誤
├── services/        # 業務邏輯（驗證、角色、活動、成員）
├── repositories/    # 記憶體儲存
├── realtime/        # WebSocket 端點、推播、在線檢查
├── api/             # HTTP 端點（FastAPI routers）
├── infra/           # 時鐘、設定（讀取 .env）
├── integrations/    # 預留給後續子功能（Google Sheets）
└── static/          # 前端 HTML、CSS、原生 JavaScript
tests/               # unit、integration、contract、frontend
scripts/             # verify_diagrams.py
diagrams/            # PlantUML 設計圖
specs/               # Spec Kit 規格文件
```
