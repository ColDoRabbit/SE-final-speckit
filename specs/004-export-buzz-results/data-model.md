# Data Model：子功能 004 匯出搶答結果

004 不新增永久儲存。活動、題目集與搶答結果沿用記憶體 repository；新物件只存在一次匯出請求期間。對應類別圖
[`diagrams/004-class.puml`](../../diagrams/004-class.puml)。

## 沿用實體

### Activity（001／003）

匯出使用 `ActivityRepository.find_latest_activity()` 取得最後建立的活動，且必須：

- `status == ActivityStatus.ENDED`
- `started_at is not None`
- `results_available() is True`

`activity_id` 用來同時查詢題目集與搶答總覽；`join_code` 用於 CSV 檔名。

### QuestionSet、Question、Blank、CellWrite（002）

| 實體 | 004 使用欄位 | 規則 |
|------|--------------|------|
| `QuestionSet` | `activity_id`、`source`、`questions` | `writable` 不作為匯出阻擋條件 |
| `SheetSource` | 試算表 id／名稱、工作表 id／名稱 | 直接沿用匯入時快照，不重新讀取定位 |
| `Question` | `number`、`kind`、`blanks` | 題號唯一，順序也是 CSV 順序 |
| `Blank` | `label`、`cell` | 單題 label `None`；題組 1..n 且唯一 |
| `CellWrite` | `cell`、`text` | 只為有 winner 的答案建立 |

### QuestionResult、Submission、BlankAnswer、BuzzBoard（003）

`BuzzBoard.results()` 依題目順序回傳每題一筆 `QuestionResult`。`winner is None` 代表未搶答；有 winner 時使用
`Submission.group_name` 與 `Submission.answers`，不把 nickname、session token、received_at 或 sequence 匯出。

## 新實體

### ExportContext（`services/result_export_service.py`）

不可變 dataclass，代表一次通過角色、階段與跨 repository 完整性檢查後的資料快照。

| 欄位 | 型別 | 規則 |
|------|------|------|
| `activity` | `Activity` | 已結束且曾開始 |
| `question_set` | `QuestionSet` | `activity_id` 與 activity 相同 |
| `results` | `list[QuestionResult]` | 與題目集題號、題型、label 完整一一對應 |

`export_context(session) -> ExportContext` 的檢查順序：

1. `session.role is Role.TEACHER`（服務層防線；HTTP 另由 `TeacherSession`／`RoleGuard` 檢查）。
2. 最新活動存在，否則 `NO_CURRENT_ACTIVITY`。
3. 活動已結束且曾開始，否則 `RESULTS_NOT_AVAILABLE`。
4. `QuestionSet` 與 `BuzzBoard` 都存在且 activity id 一致，否則 `EXPORT_DATA_MISMATCH`。
5. 題號、題型、blank labels 與 winner answers 完整唯一對應，否則 `EXPORT_DATA_MISMATCH`。

### ExportSummary（`domain/exports.py`）

不可變 dataclass，寫入成功後回傳給老師。

| 欄位 | 型別 | 說明 |
|------|------|------|
| `activity_id` | `str` | 已匯出的活動 |
| `spreadsheet_title` | `str` | 原試算表名稱 |
| `worksheet_title` | `str` | 原工作表名稱 |
| `written_question_count` | `int` | 有 winner 且完成寫入的題數 |
| `written_cell_count` | `int` | `CellWrite` 數量 |

`to_payload()` 只回上述欄位，不回 spreadsheet id、URL、儲存格位置或服務帳戶。

不變量：`0 <= written_question_count <= len(question_set.questions)`；
`written_cell_count >= written_question_count`（兩者皆為 0 時代表沒有題目被搶答）。

### CsvDocument（`domain/exports.py`）

不可變 dataclass：

| 欄位 | 型別 | 規則 |
|------|------|------|
| `filename` | `str` | `buzz-results-{join_code}.csv`；join code 僅六位數字 |
| `content` | `str` | 不含 BOM 的 Unicode CSV 文字；controller 回應時編碼為 `utf-8-sig` |

固定欄位為 `題號`、`搶答成功組別`、`答案`。不含 activity id、使用者 session 或 Google 位置。
組別與答案欄位以 `=`、`+`、`-`、`@`、Tab、CR 或 `'` 開頭時前加 `'`（FR-012；research R-33）。

## 對應演算法與不變量

對每個 `QuestionSet.questions` 中的題目：

1. 依題號找唯一 `QuestionResult`；題型必須相同。
2. 建立 `blanks_by_label`，label 不得重複；其 key 集合必須等於 `result.question.blank_labels` 集合。
3. winner 為空：不建立 writes；CSV 組別／答案為空。
4. winner 存在：確認 `activity_id`、`question_number`；建立 `answers_by_label`，label 不得重複且 key 集合等於
   `blanks_by_label`。
5. 依 `Question.blanks` 順序建立 `CellWrite(blank.cell, answer.text)`；cell 不得曾被其他題／label 使用。

所有題目走訪完後，結果中不得剩下額外題號。任一條失敗即拋 `EXPORT_DATA_MISMATCH`；gateway 尚未被呼叫。

## 狀態與副作用

```text
老師請求
  └─ export_context 驗證失敗 ─────────────▶ DomainError；無外部寫入
  └─ context 通過
       ├─ CSV build ───────────────────────▶ CsvDocument；無外部寫入
       └─ build_writes 驗證完成
            ├─ writes 為空 ───────────────▶ ExportSummary(0, 0)；不呼叫 Google
            ├─ Google 失敗 ───────────────▶ DomainError；不顯示成功
            └─ Google 成功 ───────────────▶ ExportSummary
```

重複寫回不修改任何 repository，也不保存「已匯出」旗標；每次從相同結果建立相同 writes，覆寫相同位置。
