# Data Model：子功能 002 匯入 Guided Notes

所有實體都在 `src/quiz_app/domain/questions.py`（不可變的 `@dataclass(frozen=True)`，`QuestionKind` 為
`StrEnum`），只存在伺服器記憶體（R-18）。對應類別圖 [`diagrams/002-class.puml`](../../diagrams/002-class.puml)。
列號與欄號一律為**從 1 起算的試算表列號與欄號**。

## 實體

### SheetUrl（FR-004、FR-006；R-16）

| 欄位 | 型別 | 規則 |
|------|------|------|
| `url` | `str` | 老師輸入的網址（去除前後空白），之後存入 `SheetSource.url` |
| `spreadsheet_id` | `str` | `[A-Za-z0-9_-]{20,}`，取自 `/spreadsheets/d/{id}/` |
| `worksheet_id` | `int \| None` | 網址中的 `gid`；沒有時為 `None`，代表讀第一個工作表 |

`SheetUrl.parse(url: str) -> SheetUrl`（靜態方法）：去除前後空白；空白、不是 `https://docs.google.com/spreadsheets/d/`
開頭、`/d/e/` 發佈連結、id 不符時 `DomainError(INVALID_SHEET_URL)`。

### SheetSource（FR-015、FR-018）

| 欄位 | 型別 | 說明 |
|------|------|------|
| `url` | `str` | 老師輸入的網址（去除前後空白） |
| `spreadsheet_id` | `str` | |
| `spreadsheet_title` | `str` | 試算表名稱 |
| `worksheet_id` | `int` | 實際讀取的工作表 `sheetId` |
| `worksheet_title` | `str` | 顯示於題目清單（FR-018） |

### CellRange（FR-011）

| 欄位 | 型別 | 規則 |
|------|------|------|
| `start_row`、`end_row` | `int` | 1 起算、含頭含尾；`start_row <= end_row` |
| `start_column`、`end_column` | `int` | 同上 |

`contains(row, column) -> bool`。由 Google 的 GridRange（0 起算、半開、可缺少）轉換：
`start = (startIndex 或 0) + 1`、`end = endIndex 或 rowCount／columnCount`（R-12）。

### SheetGrid（FR-008 ~ FR-011）

| 欄位 | 型別 | 說明 |
|------|------|------|
| `rows` | `list[list[str]]` | 顯示文字；`rows[r-1][c-1]` 為第 r 列第 c 欄，每列長度可不同 |
| `merges` | `list[CellRange]` | 工作表中所有合併範圍 |
| `sheet_column_count` | `int` | 工作表總欄數（`gridProperties.columnCount`），≥ 有內容的欄數 |

| 方法 | 說明 |
|------|------|
| `cell(row, column) -> str` | 超出 `rows` 範圍回傳 `""` |
| `merged_range_at(row, column) -> CellRange \| None` | 包含該格的合併範圍 |
| `row_count() -> int` | 有內容的列數（`len(rows)`） |
| `column_count() -> int` | 有內容的欄數（最長列的長度） |

### WorksheetSnapshot

| 欄位 | 型別 | 說明 |
|------|------|------|
| `source` | `SheetSource` | |
| `grid` | `SheetGrid` | |
| `writable` | `bool` | 服務帳戶可修改內容（Drive `canModifyContent`）；查詢失敗時為 `False`（FR-007） |

### HeaderLocation（FR-008）

| 欄位 | 型別 |
|------|------|
| `row` | `int` |
| `number_column`、`question_column`、`answer_column` | `int` |

`question_column` 只用於定位標題列，系統不讀取題目敘述（FR-015）。

### CellPosition（FR-015）

| 欄位 | 型別 |
|------|------|
| `row`、`column` | `int`（≥ 1） |

`to_a1() -> str`：例如 `(3, 28)` → `"AB3"`，供匯出子功能與錯誤訊息使用。

### Blank（FR-010、FR-011）

| 欄位 | 型別 | 規則 |
|------|------|------|
| `label` | `int \| None` | 單題為 `None`；題組為 1..n |
| `cell` | `CellPosition` | 作答位置（FR-011，R-15 第 5 步） |
| `uses_fallback` | `bool` | 題組子填空改用標籤格時為 `True`；單題一律 `False` |

### Question（FR-009 ~ FR-013）

| 欄位 | 型別 | 規則 |
|------|------|------|
| `number` | `int` | 正整數；同一份清單中不重複（FR-012） |
| `kind` | `QuestionKind` | `SINGLE`（1 個 blank，`label=None`）或 `GROUP`（≥ 1 個 blank，label 為 1..n） |
| `blanks` | `list[Blank]` | 依列由上而下 |

| 方法 | 說明 |
|------|------|
| `blank_count() -> int` | `len(blanks)` |
| `uses_fallback() -> bool` | 任一 blank 使用替代位置 |
| `to_summary() -> dict[str, object]` | `{number, kind, blank_count, uses_fallback}`，**不含位置**（FR-018） |

### QuestionSet（FR-013 ~ FR-016、FR-018）

| 欄位 | 型別 | 說明 |
|------|------|------|
| `activity_id` | `str` | 所屬活動（001 的 `Activity.activity_id`） |
| `source` | `SheetSource` | |
| `questions` | `list[Question]` | 依學習單由上而下；長度 = 起點列數（FR-013），≥ 1 |
| `imported_at` | `datetime` | `Clock.now()`（UTC） |
| `writable` | `bool` | 來自 `WorksheetSnapshot` |
| `service_account_email` | `str \| None` | `writable` 為 `False` 時記錄應分享的服務帳戶（匯入當下由 gateway 取得），否則 `None`；讓之後查看清單時不必再讀憑證 |

| 方法 | 說明 |
|------|------|
| `missing_numbers() -> list[int]` | 1 到最大題號之間沒有出現的題號，遞增排序（FR-012） |
| `to_summary_payload() -> dict[str, object]` | API 回應的 `QuestionSetView`（[contracts](./contracts/http-api.md)），不含任何填空位置 |

### CellWrite（預留給匯出子功能；R-14）

| 欄位 | 型別 | 說明 |
|------|------|------|
| `cell` | `CellPosition` | 要寫入的儲存格 |
| `text` | `str` | 寫入的完整文字（替代位置時由匯出子功能組成「（1）答案」） |

## 關係

```text
Activity (001) 1 ──── 0..1 QuestionSet           （QuestionRepository 以 activity_id 為鍵）
QuestionSet    1 ──── 1    SheetSource
QuestionSet    1 ──── 1..* Question              （依學習單順序）
Question       1 ──── 1..* Blank
Blank          1 ──── 1    CellPosition
WorksheetSnapshot ── SheetSource、SheetGrid
SheetGrid      1 ──── 0..* CellRange
```

## 儲存：QuestionRepository（`repositories/question_repository.py`）

| 方法 | 說明 |
|------|------|
| `save(question_set) -> None` | `self._sets[question_set.activity_id] = question_set`：整份取代（FR-014） |
| `find_by_activity(activity_id) -> QuestionSet \| None` | |

## 狀態與規則

本子功能**不改變**活動狀態，只讀取（001 的 `ActivityStatus`）：

| 目前活動 | 匯入 | 查看清單 |
|----------|------|----------|
| 沒有未結束的活動 | `NO_CURRENT_ACTIVITY`（AC-015） | `question_set: null` |
| PREPARING | 允許 | 允許 |
| IN_PROGRESS | `ACTIVITY_NOT_PREPARING`（AC-006） | 允許 |
| 讀取期間活動改變或不再是 PREPARING | `ACTIVITY_CHANGED`，不保存（AC-023） | — |

- 題目清單只在匯入成功時整份取代；任何錯誤都不改變（FR-014、AC-011）。
- 不保存題目敘述（FR-015）。
- 學生無法透過 API 或 WebSocket 取得任何 QuestionSet 資料（FR-003）。
