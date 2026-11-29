# Data Model：子功能 003 搶答流程與即時同步

新實體在 `src/quiz_app/domain/buzz.py`；001 的 `Activity` 在 `domain/models.py` 擴充。全部只存在伺服器記憶體。
對應類別圖 [`diagrams/003-class.puml`](../../diagrams/003-class.puml)。

## 001 實體的擴充

### Activity（`domain/models.py`）

| 新增 | 型別 | 說明 |
|------|------|------|
| `started_at` | `datetime \| None` | 開始搶答的伺服器時間；未開始為 `None` |
| `start(now)` | `(now: datetime) -> None` | `PREPARING → IN_PROGRESS`，`started_at = now`（伺服器 `Clock.now()`）、`version + 1`；呼叫前由服務檢查階段（FR-001） |
| `results_available()` | `-> bool` | `status == ENDED and started_at is not None`（FR-004） |

`to_state_payload()` 新增 `"results_available": bool`。結束沿用 001 的 `end()`。

狀態轉換（伺服器唯一判定）：

```text
PREPARING ──start_buzz（老師、已匯入題目）──▶ IN_PROGRESS ──end_buzz（老師、確認）──▶ ENDED
    │                                              │
    └──── 建立新活動（001 FR-003）──▶ ENDED ◀──────┘   （曾開始者 results_available = true）
```

### ActivityRepository（`repositories/activity_repository.py`）

新增 `find_latest_activity() -> Activity | None`：最後建立的一場活動（可能已結束），供老師在活動結束後看結果
（FR-016）。

## 新實體（`domain/buzz.py`）

### BuzzQuestion

| 欄位 | 型別 | 說明 |
|------|------|------|
| `number` | `int` | 題號（002 `Question.number`） |
| `kind` | `QuestionKind` | 002 的 `SINGLE`／`GROUP` |
| `blank_labels` | `list[int \| None]` | 單題為 `[None]`；題組為 `[1, 2, …]`（002 `Blank.label`） |

開始搶答時由 002 `QuestionSet` 建立，之後不變；**不含**任何填空位置或題目敘述。

### BuzzGroup

| 欄位 | 型別 |
|------|------|
| `group_id` | `str` |
| `name` | `str` |

開始搶答時由 001 `Activity.groups` 建立（活動的組別在建立後不變）。

### BlankAnswer

| 欄位 | 型別 | 規則 |
|------|------|------|
| `label` | `int \| None` | 與 `BuzzQuestion.blank_labels` 一一對應 |
| `text` | `str` | 去除前後空白後 1～200 字（FR-007） |

### Submission（一筆有效作答；每組每題最多一筆，同一題可有多組，FR-009、FR-010）

2026-11-29 修正（research R-37）：原本只保存搶答成功的作答；現在每一筆有效作答都保存，搶答成功與否由該題作答
清單中的順序決定（第一筆為搶答成功），`Submission` 本身不記錄成敗。

| 欄位 | 型別 | 說明 |
|------|------|------|
| `submission_id` | `str` | uuid4 |
| `activity_id` | `str` | |
| `question_number` | `int` | |
| `group_id`、`group_name` | `str` | 送出者所屬組別 |
| `session_token` | `str` | 送出者分頁；只在伺服器內使用，不出現在任何回應或推播 |
| `nickname` | `str` | 送出者暱稱（只給老師與結果） |
| `answers` | `list[BlankAnswer]` | 依子填空順序 |
| `received_at` | `datetime` | 伺服器 `Clock.now()`（FR-017） |
| `sequence` | `int` | 該活動中第幾筆有效作答（包括未搶答成功的作答），從 1 起算（伺服器收到的順序，FR-008） |

`to_board_entry() -> dict`：老師總覽使用的內容（組別、暱稱、答案、時間、`sequence`），不含 `session_token`。
是否搶答成功（`is_winner`）由 `BuzzBoard` 在產生總覽時加上。

### QuestionResult（供 004 沿用，R-27）

| 欄位 | 型別 |
|------|------|
| `question` | `BuzzQuestion` |
| `winner` | `Submission \| None` |

`to_payload() -> dict`：結果的一題（題號、題型、搶答成功的組別名稱、每個子填空的答案）。

### BuzzBoard（一個活動一份）

| 欄位 | 型別 | 說明 |
|------|------|------|
| `activity_id` | `str` | |
| `questions` | `list[BuzzQuestion]` | 依學習單順序 |
| `groups` | `list[BuzzGroup]` | 依建立順序 |
| `version` | `int` | 老師總覽的版本：建立時為 1，每筆有效作答加 1（R-24） |
| `_submissions` | `dict[int, list[Submission]]` | 題號 → 依伺服器收到順序排列的所有有效作答（私有；2026-11-29 取代 `_winners`，R-37） |

| 方法 | 說明 |
|------|------|
| `question(number) -> BuzzQuestion` | 找不到時 `QUESTION_NOT_FOUND` |
| `record(submission) -> Submission` | 同步、不含 `await`（R-23）。同組已送出這一題：`ALREADY_SUBMITTED`，不保存、`version` 不變；否則加入該題作答清單的最後、`version + 1`（FR-009、FR-010） |
| `winner_of(number) -> Submission \| None` | 該題的第一筆作答（搶答成功）；沒有作答時為 `None`。之後收到的作答不會改變它（FR-008） |
| `submissions_of(number) -> list[Submission]` | 該題依收到順序排列的所有作答（新增，R-37） |
| `group_version(group_id) -> int` | 學生用的組別版本：1 ＋ 該組有效作答數；其他組送出時不變（新增，R-37） |
| `next_sequence() -> int` | 目前有效作答筆數 + 1 |
| `results() -> list[QuestionResult]` | 依題目順序；每題的 `winner` 為 `winner_of(number)`（R-27） |
| `to_progress_payload(group_id) -> dict` | **學生用，只含該組**：`{activity_id, version: group_version(group_id), questions: [{number, blank_labels, submitted}]}`，`submitted` 為該組是否已送出這一題；白名單欄位、不含任何答案與其他組的資訊（R-25、R-37） |
| `to_board_payload() -> dict` | **老師用**：`{activity_id, version, groups: [{group_id, name}], questions: [{number, kind, blank_labels, taken, winner_group_name, winner, submissions}]}`，`groups` 依建立順序（含尚未送出的組別，供「各組作答狀況」，AC-021）；`winner` 為第一筆的 `to_board_entry()` 或 `None`；`submissions` 為所有作答的 `to_board_entry()` 加 `is_winner`，依 `sequence` 排序（FR-014、AC-030） |
| `to_result_payload() -> dict` | 結束後：`{activity_id, questions: [QuestionResult.to_payload()]}`，只含每題搶答成功的作答（FR-015、AC-031） |

## 儲存：BuzzRepository（`repositories/buzz_repository.py`）

| 方法 | 說明 |
|------|------|
| `save(board) -> None` | 開始搶答時建立；同一活動只建立一次 |
| `find_by_activity(activity_id) -> BuzzBoard \| None` | 活動結束後仍可取得（供結果與 004） |

新活動沒有 `BuzzBoard`，自然沒有作答紀錄（FR-018、AC-027）。

## 驗證規則（`InputValidator.validate_answers(question, answers)`，001 擴充）

| 情況 | 錯誤碼 | `details` |
|------|--------|-----------|
| 答案數少於子填空數，或某個答案去除空白後為空 | `INCOMPLETE_ANSWER` | 每個未填寫的子填空一筆，例如「（2）尚未填寫」；單題為「請輸入答案」 |
| 答案數多於子填空數 | `INVALID_ANSWER` | 「這一題只有 N 個填空」 |
| 某個答案去除空白後超過 200 字 | `INVALID_ANSWER` | 「（1）超過 200 字」 |

答案保存為去除前後空白後的文字（FR-007）。
