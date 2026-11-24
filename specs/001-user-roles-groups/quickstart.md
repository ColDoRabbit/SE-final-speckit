# Quickstart：子功能 001 使用者角色與組別

本文件說明如何在本機啟動系統、執行測試，並手動驗證主要驗收準則。
資料結構與 API 細節請參考 [data-model.md](./data-model.md)、[contracts/http-api.md](./contracts/http-api.md)、
[contracts/websocket.md](./contracts/websocket.md)。

## 先決條件

| 項目 | 版本 | 用途 |
|------|------|------|
| Python | 3.11 以上（本機已確認有 3.14） | 後端 |
| Node.js | 22.12 以上（本機為 26.13）；不需安裝任何套件 | 前端純邏輯測試 `node --test`（需支援自動偵測 ES module） |
| Java | 任一可執行 `plantuml.jar` 的版本（本機為 Java 26） | 產生圖表 PNG |
| `plantuml.jar` | v1.2026.10，放在 repo 根目錄（已列入 `.gitignore`） | 憲章原則 VIII |
| 瀏覽器 | 支援 `sessionStorage`、`BroadcastChannel`、WebSocket 的新版瀏覽器 | 前端 |

## 安裝（PowerShell，於 repo 根目錄）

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

接著編輯 `.env`，把 `TEACHER_PASSCODE` 改成自己的通行碼。`.env` 不會進版控（憲章原則 II）。

## 啟動

```powershell
python -m quiz_app
```

預期結果：

- 終端機顯示伺服器在 `http://127.0.0.1:8000` 執行。
- 若 `.env` 的 `APP_HOST` 不是本機位址，程式會顯示錯誤並結束（research R-06）。

## 自動化測試（憲章原則 III）

```powershell
python -m pytest
```

預期結果：全部通過。這一個指令同時執行後端測試與前端的 `node --test` 測試（由
`tests/frontend/test_node_suite.py` 呼叫）；若找不到 Node.js 22.12 以上版本，該測試會失敗並說明原因。
測試名稱包含 AC 編號，可用 `-k` 只跑某一條，例如：

```powershell
python -m pytest -k "ac_022"
```

## 圖表一致性檢查（憲章原則 VIII）

```powershell
java -jar plantuml.jar -charset UTF-8 "./diagrams/*.puml"
```

```powershell
python scripts/verify_diagrams.py
```

預期結果：PNG 重新產生；`verify_diagrams.py` 顯示「圖表與程式一致」並以代碼 0 結束。

## 手動驗證情境（以多個瀏覽器分頁模擬）

開啟 `http://127.0.0.1:8000/`，依下表操作。每個「分頁」都是同一個瀏覽器中新開的分頁（Ctrl+T 後輸入網址）。

| # | 操作 | 預期結果 | 對應 |
|---|------|----------|------|
| 1 | 分頁 A 選「老師」，輸入錯誤通行碼 | 顯示「老師通行碼錯誤」，停在角色畫面 | AC-008 |
| 2 | 分頁 A 輸入正確通行碼，建立「第一組、第二組、第三組」 | 顯示 6 碼活動代碼與三個組別，各組 0 人 | AC-005、AC-013 |
| 3 | 分頁 B、C 選「學生」，輸入代碼、暱稱「小明」，都選第一組 | 分頁 A 在 5 秒內顯示第一組 2 人、暱稱「小明、小明」 | AC-001、AC-028、AC-022 |
| 4 | 分頁 D 選學生，不選組別就送出 | 顯示「請選擇組別」 | AC-002 |
| 5 | 分頁 D 輸入不存在的組別「第九組」 | 顯示該組別不存在 | AC-009 |
| 6 | 分頁 D 開啟 `http://127.0.0.1:8000/teacher` | 顯示「權限不足」，看不到任何活動資料 | AC-004、AC-023 |
| 7 | 分頁 B 按下「離開活動」 | 分頁 A 在 5 秒內顯示第一組 1 人 | AC-014 |
| 8 | 直接關閉分頁 C | 分頁 A 在 35 秒內顯示第一組 0 人 | AC-026 |
| 9 | 在分頁 B 重新加入後按 F5 重新整理 | 仍在第一組等待畫面，人數不重複增加 | FR-009、FR-019 |
| 10 | 分頁 A 再建立一個新活動，在確認對話框按「取消」 | 不建立新活動，原活動不變 | AC-029 |
| 11 | 分頁 A 再建立新活動並按「確認」 | 分頁 B 在 5 秒內顯示「活動已結束」並回到加入畫面 | AC-027、AC-030 |
| 12 | 分頁 B 用舊活動代碼加入 | 顯示「活動已結束，無法加入」 | AC-016 |
| 13 | 在分頁 B 上按右鍵「複製分頁」 | 新分頁回到角色進入畫面，取得新的身分（不與分頁 B 共用） | FR-019、research R-01 |
| 14 | 分頁 A 確認建立新活動，設定「甲、乙、丙」三組；另開 6 個學生分頁，每組各 2 個 | 分頁 A 在 5 秒內顯示甲 2、乙 2、丙 2 | SC-003 |

「進行中」相關情境（AC-015、AC-019、AC-020）需要後續子功能的「開始活動」操作，本子功能以自動化
測試驗證。

## 重新啟動行為

停止伺服器（Ctrl+C）後再啟動：所有活動與身分都會清空。已開啟的分頁會收到 4401 關閉代碼並回到角色
進入畫面（spec Assumptions）。
