---

description: "子功能 002：匯入 Guided Notes — 實作任務清單"
---

# Tasks: 子功能 002：匯入 Guided Notes

**Input**: `specs/002-guided-notes-import/` 的設計文件
**Prerequisites**: [plan.md](./plan.md)、[spec.md](./spec.md)、[research.md](./research.md)、
[data-model.md](./data-model.md)、[contracts/http-api.md](./contracts/http-api.md)、[quickstart.md](./quickstart.md)、
`diagrams/002-*.puml`

**Tests**: 依憲章原則 III，每個功能都要有至少一個正常案例與一個邊界案例的自動化測試，因此本清單包含
測試任務。測試先寫、先確認失敗，再實作。002 的測試檔名以 `test_002_` 開頭，整合測試函式名稱以
`test_002_ac_###_` 開頭（例如 `test_002_ac_003_shifted_table_same_result`），避免與 001 撞名（research R-20）。

**Mock 原則**：所有測試一律使用 `FakeGuidedNotesGateway`（T013）或模擬的 HTTP session（T026），**不得**
連線 Google、不得讀取真實憑證（憲章原則 II、III；research R-14）。

**Traceability**: 依憲章原則 VI，每個任務在描述最後以括號標註對應的 FR／AC／SC；純基礎建設任務標註
`Setup` 或其支援的需求。FR-017、AC-022 已於 2026-11-24 移除，不使用這兩個編號。

**Organization**: US1＝以網址匯入題目（P1），US2＝查看題目清單（P2），US3＝填空位置（P3）。

## Format: `[ID] [P?] [Story] Description`

- **[P]**：可平行執行（不同檔案，且不依賴尚未完成的任務）
- **[Story]**：所屬 user story（US1、US2、US3）
- 路徑皆相對於 repo 根目錄

## Phase 關卡（憲章原則 III）

每個 Phase 結束時執行下列**單一**指令，回報**實際執行的指令與結果**（通過／失敗數量、失敗說明）。
全部通過才可進入下一個 Phase：

```powershell
python -m pytest
```

001 的全部測試（含 `test_verify_diagrams.py` 與前端 `node --test`）在每個 Phase 都必須維持通過。

---

## Phase 1: Setup（相依套件、設定與圖表驗證工具）

**Purpose**: 加入 Google 相依與設定，並讓圖表驗證工具能處理多份圖表（先維持只驗證 001）

- [X] T001 更新相依套件，檔案：pyproject.toml（Setup；research R-12）。內容如下：
  - `dependencies` 加入 `google-auth>=2.30`、`requests>=2.32`。
  - `dev` 加入 `types-requests>=2.32`。
  - 新增 `[[tool.mypy.overrides]]`：`module = ["google.*"]`、`ignore_missing_imports = true`（只在
    `google-auth` 缺少型別資訊時需要；不得放寬 `quiz_app` 自身的檢查）。
    **實作結果**：`google-auth` 2.63 已附 `py.typed`，不需要 override，未加入。

  完成後執行 `python -m pip install -e ".[dev]"`，並確認 `python -m pytest` 仍全部通過。
- [X] T002 [P] 更新 `.env.example` 與 `.gitignore`，檔案：.env.example、.gitignore（Setup；FR-005；憲章原則 II；research R-13）
  - `.env.example` 新增 `GOOGLE_SERVICE_ACCOUNT_FILE=C:/path/outside/repo/YOUR_SERVICE_ACCOUNT_KEY.json`，
    上方以繁體中文註解說明：服務帳戶 JSON 金鑰檔的路徑、檔案必須放在專案資料夾以外、不得進版控、
    未設定時無法匯入題目。
  - `.gitignore` 新增 `*service-account*.json`、`credentials*.json`（防呆，不取代「放在專案外」的規定）。
  - 兩個檔案都已是無 BOM 的 UTF-8，編輯時維持此編碼（CLAUDE.md）；不需重新存檔或轉碼。
- [X] T003 [P] `Settings` 新增 `google_service_account_file: Path | None = None`（對應環境變數
  `GOOGLE_SERVICE_ACCOUNT_FILE`），並在 docstring 註明不得在 repr／log 中輸出金鑰內容；同時撰寫單元測試：
  未設定時為 `None`、設定時轉為 `Path`、`repr(settings)` 不含路徑以外的機敏內容。檔案：
  src/quiz_app/infra/settings.py、tests/unit/test_002_settings.py（FR-005；research R-13）
- [X] T004 先擴充 `verify_diagrams.py` 的測試，檔案：tests/unit/test_verify_diagrams.py（Setup；憲章原則 VIII；research R-20）。新增案例：
  - `--class-diagram`、`--component-diagram`、`--plan` 可重複指定；兩份類別圖中同名類別的方法與列舉成員
    會合併（例如 A 圖的 `ErrorCode` 有 `X`、B 圖的 `ErrorCode <<001 擴充>>` 有 `Y`，程式有 `X`、`Y` 時通過）。
  - 只寫 `class Foo <<001>>`（沒有大括號）的引用不會覆蓋另一份圖已列出的成員。
  - 組件名稱 `"Foo <<001 擴充>>\n說明"` 去除 `<<…>>` 後以 `Foo` 比對 plan 對應表。
  - 多份 plan 的「圖表與程式對應」表會合併。
  - `integrations/` 套件中未出現在類別圖的公開類別會被回報。
  - 既有 12 個測試不修改仍然通過。
- [X] T005 實作 `verify_diagrams.py` 多圖表支援，檔案：scripts/verify_diagrams.py（Setup；research R-20）。內容如下：
  - `DiagramVerifier` 的 `class_diagram`、`component_diagram`、`plan` 改為 `list[Path]`；解析時依序讀取並
    以類別名稱合併 `methods`、`enum_members`（聯集）。
  - 組件名稱以 `re.sub(r"\s*<<[^>]*>>", "", name).strip()` 去除標記。
  - `CHECKED_PACKAGES` 加入 `"integrations"`。
  - 命令列參數改為 `action="append"`。
  - **預設值暫時維持只有 001**（`ACTIVE_FEATURES = ("001",)`：`diagrams/001-class.puml`、
    `diagrams/001-component.puml`、`specs/001-*/plan.md`），因為 002 的程式在 Phase 6 前尚未完成；
    T049 再把 `"002"` 加入。
  - **實作補充**：未啟用子功能的類別圖作為參考圖，只用於「程式 → 類別圖」方向（research R-20）。
  - 執行 `python scripts/verify_diagrams.py` 仍輸出「圖表與程式一致」。

**Checkpoint**: 執行 Phase 關卡指令並回報結果。

---

## Phase 2: Foundational（domain 模型、錯誤碼、儲存、gateway 介面與測試輔助）

**Purpose**: 所有 user story 共用的資料結構與測試基礎；完成前不得開始任何 user story

### 測試（先寫、確認失敗）

- [X] T006 [P] 撰寫 domain 模型單元測試，檔案：tests/unit/test_002_question_models.py（FR-011、FR-012、FR-015、FR-018；data-model）。案例：
  - `CellPosition.to_a1()`：`(1, 1)`→`"A1"`、`(3, 26)`→`"Z3"`、`(3, 28)`→`"AB3"`、`(10, 703)`→`"AAA10"`。
  - `CellRange.contains`：邊界（四個角）為 `True`，範圍外一格為 `False`。
  - `SheetGrid.cell`：超出 `rows` 範圍或列長不足時回傳 `""`；`row_count()`＝`len(rows)`；
    `column_count()`＝最長列長度；`merged_range_at` 找到包含該格的範圍、找不到回 `None`。
  - `Question.blank_count()`、`uses_fallback()`（任一 blank 為 `True` 即 `True`）、`to_summary()` 只有
    `number`、`kind`、`blank_count`、`uses_fallback` 四個鍵（不含位置）。
  - `QuestionSet.missing_numbers()`：題號 `[1, 2, 4, 5]`→`[3]`；`[1, 2, 3]`→`[]`；`[2, 5]`→`[1, 3, 4]`。
  - `QuestionSet.to_summary_payload()` 符合 [contracts](./contracts/http-api.md) 的 `QuestionSetView`
    （`imported_at` 為 ISO 8601 UTC、`total`、`missing_numbers`、`service_account_email`），且序列化結果中
    沒有任何 `row`、`column`、`cell` 欄位。
- [X] T007 [P] 撰寫錯誤碼單元測試，檔案：tests/unit/test_002_error_codes.py（FR-002、FR-004、FR-005、FR-006、FR-008、FR-010、FR-012、FR-013；憲章原則 I）
  - 以參數化測試逐一驗證 13 個新錯誤碼的 HTTP 狀態與 `message` 與 contracts 錯誤碼表**逐字相同**：
    `INVALID_SHEET_URL` 422、`GOOGLE_NOT_CONFIGURED` 503、`SHEET_NOT_FOUND` 422、`WORKSHEET_NOT_FOUND` 422、
    `SHEET_ACCESS_DENIED` 422、`SHEET_UNAVAILABLE` 502、`HEADER_NOT_FOUND` 422、`NO_QUESTIONS` 422、
    `DUPLICATE_QUESTION_NUMBER` 422、`INVALID_BLANK_LABELS` 422、`NO_CURRENT_ACTIVITY` 409、
    `ACTIVITY_NOT_PREPARING` 409、`ACTIVITY_CHANGED` 409。
  - 001 既有的 16 個錯誤碼不變。
- [X] T008 [P] 撰寫 `QuestionRepository` 單元測試，檔案：tests/unit/test_002_question_repository.py（FR-014、FR-016）：
  `save` 後 `find_by_activity` 取回同一份；同一活動再次 `save` 整份取代；不同活動互不影響；未匯入的活動回 `None`。

### 實作

- [X] T009 [P] 實作 domain 模型，檔案：src/quiz_app/domain/questions.py（FR-009 ~ FR-016、FR-018；data-model）。內容如下：
  - 全部為 `@dataclass(frozen=True)`；`QuestionKind(StrEnum)` 成員 `SINGLE`、`GROUP`。
  - `SheetSource(url, spreadsheet_id, spreadsheet_title, worksheet_id: int, worksheet_title)`。
  - `CellRange(start_row, start_column, end_row, end_column)`：1 起算、含頭含尾，`contains(row, column)`。
  - `SheetGrid(rows: list[list[str]], merges: list[CellRange], sheet_column_count: int)` 與方法
    `cell`、`merged_range_at`、`row_count`、`column_count`（「超出 `rows` 範圍回傳 `""`」）。
  - `WorksheetSnapshot(source, grid, writable: bool)`、`HeaderLocation(row, number_column, question_column, answer_column)`。
  - `CellPosition(row, column)` 與 `to_a1()`；`Blank(label: int | None, cell: CellPosition, uses_fallback: bool)`。
  - `Question(number: int, kind: QuestionKind, blanks: list[Blank])` 與 `blank_count`、`uses_fallback`、`to_summary`。
  - `QuestionSet(activity_id, source, questions, imported_at: datetime, writable: bool, service_account_email: str | None)`
    與 `missing_numbers`、`to_summary_payload`（`service_account_email` 只在 `writable` 為 `False` 時輸出，否則 `null`）。
  - `CellWrite(cell: CellPosition, text: str)`（預留給匯出子功能）。
  - `SheetUrl` 先建立欄位 `spreadsheet_id: str`、`worksheet_id: int | None`，`parse` 於 T021 實作。
  - 模組內不得 import 任何 Google 或網路套件。
- [X] T010 [P] 擴充錯誤碼，檔案：src/quiz_app/domain/errors.py（憲章原則 I；contracts 錯誤碼表）：`ErrorCode` 新增 13 個成員，
  `_ERROR_SPECS` 加入與 contracts 逐字相同的 HTTP 狀態與 `message`；更新 docstring 的錯誤碼數量。
- [X] T011 [P] 實作 `QuestionRepository`，檔案：src/quiz_app/repositories/question_repository.py（FR-014、FR-016）：
  `save(question_set) -> None`（`self._sets[activity_id] = question_set`，單一指派、整份取代）、
  `find_by_activity(activity_id) -> QuestionSet | None`。
- [X] T012 [P] 定義 gateway 介面，檔案：src/quiz_app/integrations/guided_notes_gateway.py、src/quiz_app/integrations/__init__.py（FR-005、FR-006；research R-14）
  - `class GuidedNotesGateway(Protocol)`：`async def fetch_worksheet(self, sheet_url: SheetUrl) -> WorksheetSnapshot`、
    `def service_account_email(self) -> str`、`async def write_cells(self, source: SheetSource, writes: list[CellWrite]) -> None`。
  - docstring 寫明各方法可能拋出的 `DomainError` 錯誤碼，以及 `write_cells` 預留給匯出子功能。
  - 更新 `integrations/__init__.py` 的說明：已實作 `GuidedNotesGateway` 與 `GoogleSheetsGateway`。
- [X] T013 [P] 建立測試用假 gateway，檔案：tests/support/__init__.py、tests/support/fake_guided_notes_gateway.py（憲章原則 III；research R-14）。`FakeGuidedNotesGateway` 內容如下：
  - 建構參數：`worksheets: list[tuple[int, str, SheetGrid]]`（依順序為 `sheetId`、名稱、內容；第一個即「第一個工作表」）、
    `spreadsheet_title="測試學習單"`、`writable=True`、`email="quiz-app@example-project.iam.gserviceaccount.com"`。
  - `fetch_worksheet`：依 `SheetUrl.worksheet_id` 選擇工作表，`None` 時取第一個；找不到時拋出
    `DomainError.of(WORKSHEET_NOT_FOUND)`；回傳 `WorksheetSnapshot`。
  - `fail_with: ErrorCode | None`：設定後 `fetch_worksheet` 直接拋出該錯誤（`SHEET_ACCESS_DENIED` 時 `details` 含 email）。
  - `on_fetch: Callable[[], None] | None`：在回傳前呼叫，用來模擬「讀取期間」活動被改變（AC-023）。
  - `fetch_count` 計數；`writes: list[tuple[SheetSource, list[CellWrite]]]` 記錄 `write_cells` 的呼叫。
- [X] T014 [P] 建立學習單產生器，檔案：tests/support/guided_notes_builder.py（FR-008 ~ FR-011；SC-002；research R-14）。內容如下：
  - 輸入題目定義：`single(number)`、`group(number, blank_count)`，可指定題號儲存格是否合併、
    子填空標籤用全形或半形、標籤格是否與右格合併。
  - 輸出 `SheetGrid`，預設版面與助教範本一致：上方 2 列標題文字、標題列「題號｜題目｜作答｜（答案欄）」、
    每題之間 1 列空白分隔列；題目欄填入假的題目敘述（用來驗證不會被保存）。
  - 變形選項：`shift_rows`、`shift_columns`（AC-003）、`column_order`（例如把「作答」移到「題目」左邊）、
    `extra_columns`（插入「備註」欄）、`extra_blank_rows`（AC-009）、`sheet_column_count`（預設為有內容欄數＋5，
    設為「作答」欄號時模擬作答欄是最後一欄，AC-025）。
  - 提供 `expected_answer_cell(number, label)` 回傳該填空依 FR-011 應有的 `CellPosition`，供 US3 測試比對。
- [X] T015 組裝與注入 gateway，檔案：src/quiz_app/main.py、tests/conftest.py（Setup；research R-14）
  - `AppContainer` 新增 `question_repository: QuestionRepository`、`guided_notes_gateway: GuidedNotesGateway | None`。
  - `create_app(settings=None, clock=None, guided_notes_gateway: GuidedNotesGateway | None = None)`：注入時使用注入的
    gateway（預設 `GoogleSheetsGateway` 於 T029 加入）。
  - `tests/conftest.py`：新增 `fake_gateway` 夾具（預設一個 6 題單題的工作表）並傳入 `create_app`；新增
    `import_questions(client, token, url)` 輔助函式；`settings` 夾具**明確傳入** `google_service_account_file=None`
    （`_env_file=None` 只停用 `.env`，系統環境變數仍會被讀取；明確傳入才能確保測試不會讀到開發者的真實金鑰，憲章原則 III）。

**Checkpoint**: 執行 Phase 關卡指令並回報結果。

---

## Phase 3: User Story 1 — 老師以試算表網址匯入題目（Priority: P1）🎯 MVP

**Goal**: 老師在「準備中」的活動貼上網址並匯入，系統依標題列與題號解析題目並整份取代，各種錯誤都有清楚訊息。

**Independent Test**: 以假 gateway 提供學習單，`POST /api/teacher/questions/import` 回傳正確的題數與題型；
網址錯誤、沒有權限、格式不符、活動狀態不符時回傳對應錯誤碼，且原題目不變。

### 測試（先寫、確認失敗）

- [X] T016 [P] [US1] 撰寫 `SheetUrl.parse` 單元測試，檔案：tests/unit/test_002_sheet_url.py（FR-004、FR-006；AC-004）。案例：
  - 接受：`…/d/{id}/edit`、`…/d/{id}/edit#gid=0`、`…/d/{id}/edit?gid=123#gid=123`、`…/d/{id}/htmlview?gid=5`、前後有空白；
    `#gid` 與 `?gid` 不同時以 `#` 後的為準；沒有 gid 時 `worksheet_id is None`。
  - 拒絕（`INVALID_SHEET_URL`，`details` 含正確網址的樣子）：空字串、只有空白、`https://example.com`、
    `http://docs.google.com/spreadsheets/d/{id}`（非 https）、Google 文件 `…/document/d/{id}`、
    發佈連結 `…/spreadsheets/d/e/2PACX-…/pubhtml`、id 少於 20 字元、`gid=abc`。
- [X] T017 [P] [US1] 撰寫 `GuidedNotesParser` 單元測試，檔案：tests/unit/test_002_guided_notes_parser.py（FR-008 ~ FR-013；AC-001 ~ AC-003、AC-005、AC-009、AC-010、AC-020、AC-021、AC-027、AC-028；憲章原則 V）。以 T014 產生器建立資料：
  - 標題列：標題前後有空白仍可定位；三個標題分散在不同列時 `HEADER_NOT_FOUND`，`details` 列出缺少的標題；
    「作答」改成「答案」時 `details` 為「找不到「作答」。」；標題列上方有說明文字不影響；表格中重複的標題列被略過。
  - 起點列：「題號」欄為 `"3"`、`" 3 "`、`"3.0"`、`"3.00"` 都視為題號 3，`"1.0"` 視為題號 1；`"例"`、`"3.5"`、`"3.01"`、
    `"-1"`、`"0"`、`"0.0"`、空白不是起點；空白分隔列不成為題目（FR-009）。
  - 6 題單題 → 6 個 `SINGLE`（AC-001）；2 個題組（各 2 子填空）＋2 單題 → 4 題，第 1、2 題 `GROUP` 且 2 個 blank（AC-002）。
  - 題號儲存格**未合併**的題組仍判定為同一題組。
  - 平移 5 列 2 欄（AC-003）、作答欄移到題目欄左邊＋插入其他欄＋插入空白列（AC-009）：題號、題型、子填空數與原版相同。
  - 標題列下方沒有題號 → `NO_QUESTIONS`（AC-010）。
  - 兩個起點列都是 3 → `DUPLICATE_QUESTION_NUMBER`，`details` 為「題號 3：第 X、Y 列」（AC-027）；`"3"` 與 `"3.0"` 也算重複。
  - 題號儲存格未合併、題組的每一列都填同一題號 → `DUPLICATE_QUESTION_NUMBER`，`details` 列出所有列，錯誤訊息含
    「只保留第一列的題號或把題號儲存格合併」（spec 邊界情況、FR-012）。
  - 題號 1、2、4、5 → 解析成功、4 題（AC-028 的提醒由 `missing_numbers` 測試）。
  - 標籤（1）（3）→ `INVALID_BLANK_LABELS`，`details` 指出題號（AC-020）；（2）（3）、（1）（1）同樣失敗。
  - 半形 `(1)`、`(2)`，以及全半形混用、標籤後接文字「（1）光合作用」都可辨識（AC-021）。
  - 回傳的 `Question` 物件中不含題目敘述文字（FR-015）。
- [X] T018 [P] [US1] 撰寫 `QuestionImportService` 單元測試，檔案：tests/unit/test_002_question_import_service.py（FR-001、FR-002、FR-014、FR-016；AC-006、AC-008、AC-011、AC-015、AC-016、AC-023）。使用 FakeClock、假 gateway 與真實 repository：
  - 沒有活動 → `NO_CURRENT_ACTIVITY`；IN_PROGRESS → `ACTIVITY_NOT_PREPARING`；兩者都**不呼叫** gateway（`fetch_count == 0`）。
  - 網址錯誤 → `INVALID_SHEET_URL`，不呼叫 gateway。
  - gateway 拋出的錯誤原樣傳出，repository 內原題目不變（AC-011）。
  - `on_fetch` 中結束活動、或建立新活動 → `ACTIVITY_CHANGED`，不保存（AC-023）。
  - 成功：`imported_at == clock.now()`；再次匯入整份取代（AC-008）；`writable=False` 時 `service_account_email` 為 gateway
    的 email，`writable=True` 時為 `None`（AC-016）。
  - 學生 session 呼叫 → `FORBIDDEN`（防禦性檢查，FR-001）。
- [X] T019 [P] [US1] 撰寫 US1 整合測試，檔案：tests/integration/test_002_us1_import.py（FR-001 ~ FR-014、FR-016；AC-001 ~ AC-011、AC-015 ~ AC-018、AC-020、AC-021、AC-023、AC-027 ~ AC-031）。以 `TestClient`、`seed_activity`、`fake_gateway`，每條 AC 一個 `test_002_ac_###_…`：
  - AC-001、AC-002、AC-003、AC-009：回應的 `question_set.questions` 題號、題型、子填空數正確。
  - AC-004：網址錯誤（422 `INVALID_SHEET_URL`）與 `fail_with=SHEET_ACCESS_DENIED`（422，`details` 含服務帳戶 email），之後 GET 仍為原題目。
  - AC-005、AC-010、AC-011、AC-020、AC-027：對應錯誤碼，且先匯入的 6 題保持不變。
  - AC-006：活動 IN_PROGRESS → 409 `ACTIVITY_NOT_PREPARING`；AC-015：沒有活動 → 409 `NO_CURRENT_ACTIVITY`。
  - AC-007：學生 token → 403 `FORBIDDEN` 且回應不含 `question_set`；沒有 token → 401。
  - AC-008：先 6 題再 4 題，只剩 4 題。
  - AC-016：`writable=False` → 200 且 `writable` 為 `false`、`service_account_email` 有值。
  - AC-017：建立**未注入** gateway 的 app（`google_service_account_file=None`，使用真實 `GoogleSheetsGateway`）→ 503 `GOOGLE_NOT_CONFIGURED`，且沒有任何對外連線；
    同時以 `caplog` 確認建立 app 時記錄了「未設定 Google 服務帳戶金鑰（GOOGLE_SERVICE_ACCOUNT_FILE），匯入題目功能停用」
    警告（憲章原則 II；research R-13）。
  - AC-018：以 001 的 `POST /api/teacher/activities`（`confirm_end_current: true`）建立新活動後，GET 為 `question_set: null`。
  - AC-021：半形標籤的題組。AC-023：`on_fetch` 結束活動 → 409 `ACTIVITY_CHANGED`。
  - AC-028：題號 1、2、4、5 → 200，`missing_numbers == [3]`。
  - AC-029、AC-030、AC-031：兩個工作表（6 題、4 題）；第二個工作表的 gid → 4 題且 `worksheet_title` 為第二個名稱；
    沒有 gid → 6 題；不存在的 gid → 422 `WORKSHEET_NOT_FOUND`。
  - **實作補充**：「題目不變」與 AC-018 以 `container.question_repository` 驗證，因為查看清單的 GET 端點屬於 US2（T035）。
- [X] T020 [P] [US1] 撰寫 US1 契約測試，檔案：tests/contract/test_002_question_contract.py（contracts/http-api.md）：
  POST 成功回應的欄位與型別符合 `QuestionSetView`；缺少 `sheet_url` → 422 `INVALID_REQUEST`（001 的錯誤格式）；
  檢查順序：活動 IN_PROGRESS 且網址錯誤時回 `ACTIVITY_NOT_PREPARING`（先檢查活動）、學生 token 且網址錯誤時回 403；
  每個 002 錯誤回應都符合 `{error: {code, message, details}}`。

### 實作

- [X] T021 [US1] 實作 `SheetUrl.parse`（靜態方法），檔案：src/quiz_app/domain/questions.py（FR-004、FR-006；research R-16）：
  只接受 `https://docs.google.com/spreadsheets/d/{id}`，`{id}` 符合 `[A-Za-z0-9_-]{20,}` 且不是 `e`；`gid` 取自 `#gid=`、`?gid=`、`&gid=`，
  有多個時以 `#` 後的為準，必須為非負整數；不符時拋出 `DomainError.of(INVALID_SHEET_URL, [ValidationError("sheet_url",
  "網址應類似 https://docs.google.com/spreadsheets/d/…/edit#gid=…")])`。
- [X] T022 [US1] 實作 `GuidedNotesParser`，檔案：src/quiz_app/services/guided_notes_parser.py（FR-008 ~ FR-013；research R-15；憲章原則 V）。方法與類別圖相同：
  - `HEADER_TITLES = ("題號", "題目", "作答")`；`parse(grid) -> list[Question]` 依序呼叫下列私有方法。
  - `_locate_header`：第一個同時含三個標題（`strip()` 後完全相等）的列；找不到時以「出現最多標題的列」決定缺少哪些標題放入 `details`。
  - `_find_question_rows`：標題列下方「題號」欄 `strip()` 後符合 `^([1-9][0-9]*)(\.0+)?$` 的列，題號取第一個群組的整數
    （「1.0」→ 1、「3.00」→ 3；「3.5」不符合）；回傳 `(start_row, number)` 清單；
    範圍到下一個起點列的前一列，最後一題到 `grid.row_count()`；沒有時 `NO_QUESTIONS`。
  - `_check_duplicate_numbers`：重複題號 → `DUPLICATE_QUESTION_NUMBER`，每個題號一筆 `details`「題號 3：第 8、15 列」；
    不自動把連續相同的題號合併成同一題（research R-15）。
  - `_parse_blank_label`：`^[（(]\s*([1-9][0-9]*)\s*[）)]`（全形與半形可混用）。
  - `_build_question`：沒有標籤為 `SINGLE`；標籤依列必須為 1..n，否則 `INVALID_BLANK_LABELS`（每題一筆 `details`，例如「題號 2：缺少（2）」）。
  - `_resolve_answer_cell(grid, row, column, is_group)`：單題取合併範圍左上角；題組取右格，標籤格與右格同屬一個
    `CellRange` 或 `column + 1 > grid.sheet_column_count` 時改用標籤格並回傳 `uses_fallback=True`（FR-011）。
  - 錯誤回報順序：`HEADER_NOT_FOUND` → `NO_QUESTIONS` → `DUPLICATE_QUESTION_NUMBER` → `INVALID_BLANK_LABELS`。
  - 不得 import Google 或網路相關模組；不得寫死任何列號、欄號或儲存格位址。
- [X] T023 [US1] 實作 `QuestionImportService`，檔案：src/quiz_app/services/question_import_service.py（FR-001、FR-002、FR-014、FR-016；research R-18）：
  - 建構參數：`ActivityRepository`、`GuidedNotesGateway`、`GuidedNotesParser`、`QuestionRepository`、`Clock`。
  - `async import_questions(session, sheet_url) -> QuestionSet`：檢查老師角色 → `_require_preparing_activity()` →
    `SheetUrl.parse` → `await fetch_worksheet` → `parse` → 重新確認目前活動的 `activity_id` 相同且為 PREPARING，否則
    `ACTIVITY_CHANGED` → `writable` 為 `False` 時取 `service_account_email()` → 建立 `QuestionSet` → `save`。
  - 任何一步失敗都不呼叫 `save`；不吞例外。
- [X] T024 [P] [US1] 新增請求模型，檔案：src/quiz_app/api/schemas.py：`ImportQuestionsRequest(sheet_url: str)`（缺少或非字串由 001 的處理器轉為 `INVALID_REQUEST`）。（FR-004）
- [X] T025 [US1] 實作 POST 端點，檔案：src/quiz_app/api/question_controller.py（FR-001、FR-002、FR-014；contracts）：
  `APIRouter(prefix="/api/teacher/questions")`；`POST /import` 以 001 的 `teacher_session` 相依檢查角色，呼叫
  `await question_import_service.import_questions(...)`，回傳 `{"question_set": question_set.to_summary_payload()}`。
- [X] T026 [P] [US1] 撰寫 `GoogleSheetsGateway` 讀取的單元測試，檔案：tests/unit/test_002_google_sheets_gateway.py（FR-005 ~ FR-007、FR-011；research R-12、R-13、R-17）。以注入的假 `credentials_loader` 與假 session（記錄請求、回傳預設 JSON 或狀態碼）測試：
  - `google_service_account_file` 為 `None`、檔案不存在、內容不是有效的服務帳戶 JSON → `GOOGLE_NOT_CONFIGURED`，`details` 為空、
    訊息不含路徑；憑證只在第一次 `fetch_worksheet` 或 `service_account_email` 時載入一次。
  - 請求 1 的網址含 `fields=properties.title,sheets(properties(sheetId,title,index,gridProperties(rowCount,columnCount)),merges)`。
  - 有 gid 時選 `sheetId == gid`；沒有 gid 時選 `index == 0`；gid 不存在 → `WORKSHEET_NOT_FOUND`。
  - 請求 2 的範圍為 `'學習單'!A1:{最後一欄}{rowCount}`；名稱含 `'` 時改為 `''`；`valueRenderOption=FORMATTED_VALUE`。
  - GridRange 轉換：`{startRowIndex: 2, endRowIndex: 4, startColumnIndex: 1, endColumnIndex: 3}` → `CellRange(3, 2, 4, 3)`；
    缺少 `startRowIndex` 視為 0；缺少 `endColumnIndex` 視為 `columnCount`。
  - `sheet_column_count` 取自 `gridProperties.columnCount`。
  - Drive `canModifyContent` 為 `true`／`false`；Drive 請求失敗 → `writable=False`，匯入不中斷。
  - 狀態對應：Sheets 404 → `SHEET_NOT_FOUND`；400 → `SHEET_NOT_FOUND`（`details` 提到儲存為 Google 試算表）；403 →
    `SHEET_ACCESS_DENIED`（`details` 含 email 與「檢視者」）；429、500、逾時、連線錯誤 → `SHEET_UNAVAILABLE`。
  - 所有錯誤訊息與 `details` 都不含假金鑰中的 `private_key` 內容。
- [X] T027 [US1] 實作 `GoogleSheetsGateway` 的讀取，檔案：src/quiz_app/integrations/google_sheets_gateway.py（FR-005 ~ FR-007；research R-12、R-13、R-17）：
  - 建構參數：`settings: Settings`，以及測試用的 `credentials_loader`、`session_factory`（預設使用
    `service_account.Credentials.from_service_account_file(path, scopes=[spreadsheets, drive.metadata.readonly])` 與 `AuthorizedSession`）。
  - `service_account_email()`：回傳憑證的 `service_account_email`。
  - `async fetch_worksheet(sheet_url)`：以 `asyncio.to_thread` 依序執行 R-12 的 3 個請求（逾時 `(5, 10)` 秒），選擇工作表、
    轉換 GridRange、補齊 `values` 為 `SheetGrid`，組成 `SheetSource` 與 `WorksheetSnapshot`。
  - 錯誤依 R-17 對應；以 `logging` 記錄錯誤時只記錄狀態碼與錯誤碼，不記錄憑證、權杖或回應全文。
  - `write_cells` 先拋出 `NotImplementedError`（T042 實作）。
- [X] T028 [P] [US1] 匯入面板（前端），檔案：src/quiz_app/static/js/question_import_panel.js、src/quiz_app/static/teacher.html、src/quiz_app/static/css/app.css（FR-004、FR-018；research R-19）：
  - `teacher.html` 新增 `<section id="questions-section">`：網址輸入框、「匯入」按鈕、結果區、錯誤區。
  - `question_import_panel.js` 匯出 `mountQuestionImportPanel(root, api)`：送出時停用按鈕並顯示「匯入中…」，成功時顯示總題數與工作表名稱，
    失敗時以 001 的 `showError` 顯示 `message` 與 `details`；網址輸入框保留老師輸入的內容。
  - **實作補充**：`SheetUrl` 新增 `url` 欄位保存老師輸入的網址（data-model、類別圖已同步）；錯誤細節的長網址在窄螢幕換行。
- [X] T029 [US1] 組裝 US1，檔案：src/quiz_app/main.py（FR-001、FR-005）：`AppContainer` 新增 `guided_notes_parser`、`question_import_service`；
  未注入 gateway 時建立 `GoogleSheetsGateway(settings)`（不在啟動時解析憑證）；`google_service_account_file` 未設定或檔案不存在時，
  以 `logging.warning` 記錄「未設定 Google 服務帳戶金鑰（GOOGLE_SERVICE_ACCOUNT_FILE），匯入題目功能停用」，不輸出路徑或檔案內容
  （憲章原則 II；research R-13）；掛載 `question_controller.router`。
- [X] T030 [US1] 在老師畫面掛上匯入面板，檔案：src/quiz_app/static/js/teacher_console_view.js（FR-002）：目前活動存在時顯示
  `questions-section`；匯入失敗時保留原本顯示的結果。

**Checkpoint**: 執行 Phase 關卡指令並回報結果；手動執行 quickstart 情境 1、5。

---

## Phase 4: User Story 2 — 老師查看匯入後的題目清單（Priority: P2）

**Goal**: 老師看到每題的題號、題型、子填空數、總題數與工作表名稱；重新整理後仍在；學生取不到任何題目資訊。

**Independent Test**: 匯入後 `GET /api/teacher/questions` 回傳同一份清單；學生 token 被拒；前端依
`questionPanelState` 顯示提醒。

### 測試（先寫、確認失敗）

- [X] T031 [P] [US2] 撰寫 US2 整合測試，檔案：tests/integration/test_002_us2_question_list.py（FR-001、FR-003、FR-018、FR-019；AC-014、AC-018、AC-019、AC-024、AC-028）：
  - AC-014：學生 token GET → 403 且回應中沒有 `question_set`、題號或工作表名稱；沒有 token → 401。
  - AC-019：匯入 4 題後連續兩次 GET，內容與匯入回應相同。
  - 尚未匯入、沒有活動 → `{"question_set": null}`；活動改為 IN_PROGRESS 後仍可 GET。
  - 清單中使用替代位置的題目 `uses_fallback` 為 `true`（AC-024 的清單標示）；題號不連續時 `missing_numbers` 有值（AC-028）。
  - 回應不含任何填空位置與題目敘述（FR-018）。
  - FR-003：學生建立 WebSocket 連線後老師匯入，學生在 1 秒內收不到任何訊息，且學生端所有回應不含題目資訊。
  - **實作補充**：沿用 001 的做法，老師匯入後學生送出未知訊息，確認下一則收到的就是 `UNKNOWN_MESSAGE` 回覆（中間沒有推播），不以等待逾時判斷。
- [X] T032 [P] [US2] 補充契約測試，檔案：tests/contract/test_002_question_contract.py（contracts）：GET 的兩種回應（`QuestionSetView`、`null`）
  欄位與型別；`service_account_email` 在 `writable` 為 `true` 時為 `null`。
- [X] T033 [P] [US2] 撰寫 `questionPanelState` 的 Node 測試，檔案：tests/frontend/view_state.test.mjs（FR-002、FR-007、FR-011、FR-012、FR-018、FR-019；research R-19）：
  - 沒有活動 → 隱藏面板；PREPARING → 可匯入；IN_PROGRESS → 不可匯入但顯示清單。
  - `question_set` 為 `null` → 顯示「尚未匯入題目」。
  - `writable: false` → 提醒「之後匯出答案需要編輯權限」並帶出 `service_account_email`。
  - `missing_numbers: [3]` → 提醒「缺少第 3 題」；多個題號以「、」連接。
  - `uses_fallback: true` 的題目 → 標示「答案會接在標籤後面寫入」。
  - 題型 `SINGLE`／`GROUP` 對應顯示「單題」／「題組」。

### 實作

- [X] T034 [US2] 實作 `get_question_set`，檔案：src/quiz_app/services/question_import_service.py（FR-019）：檢查老師角色；取目前活動（PREPARING 或
  IN_PROGRESS），沒有時回 `None`；回傳 `QuestionRepository.find_by_activity(activity_id)`。
- [X] T035 [US2] 實作 GET 端點，檔案：src/quiz_app/api/question_controller.py（FR-001、FR-018、FR-019）：`GET /api/teacher/questions` 以 `teacher_session` 檢查角色，
  回傳 `{"question_set": payload 或 None}`。
- [X] T036 [P] [US2] 實作 `questionPanelState(activity, questionSet)`，檔案：src/quiz_app/static/js/view_state.js（R-19）：回傳
  `{ visible, canImport, emptyMessage, reminders: string[], rows: [{ number, kindLabel, blankCount, fallbackNote }] }`，不碰 DOM。
  - **實作補充**：另回傳 `summary`（「共 N 題（工作表：X）」）；已結束的活動也隱藏面板。
- [X] T037 [US2] 題目清單呈現，檔案：src/quiz_app/static/js/question_import_panel.js、src/quiz_app/static/teacher.html、src/quiz_app/static/css/app.css（FR-018；AC-001、AC-002、AC-016、AC-024、AC-028）：
  依 `questionPanelState` 顯示清單表格（題號、題型、子填空數、替代位置標示）、總題數、工作表名稱與提醒；匯入成功後以回應更新。
- [X] T038 [US2] 老師畫面載入與重新整理，檔案：src/quiz_app/static/js/teacher_console_view.js（FR-019；AC-018、AC-019）：頁面載入與建立新活動後呼叫
  `GET /api/teacher/questions`；活動狀態改變（`activity.state_changed`）時重新計算 `questionPanelState`。

**Checkpoint**: 執行 Phase 關卡指令並回報結果；手動執行 quickstart 情境 13 ~ 15。

---

## Phase 5: User Story 3 — 匯出功能取得每個填空格的位置（Priority: P3）

**Goal**: 每個填空的作答位置依 FR-011 正確記錄並隨表格平移；gateway 預留寫入方法。

**Independent Test**: 以產生器建立的學習單匯入後，repository 中每個 blank 的位置與 `expected_answer_cell` 逐一相符。

### 測試（先寫、確認失敗）

- [X] T039 [P] [US3] 撰寫 US3 整合測試，檔案：tests/integration/test_002_us3_blank_positions.py（FR-011、FR-015；AC-003、AC-012、AC-013、AC-024 ~ AC-026）。透過 HTTP 匯入後，從
  `container.question_repository` 取出 `QuestionSet` 比對：
  - AC-012：第 3 題單題的位置為（第 3 題起點列, 作答欄），`uses_fallback` 為 `False`。
  - AC-013：第 1 題題組的 blank（1）（2）在各自標籤列的「作答欄＋1」，`uses_fallback` 為 `False`。
  - AC-024：標籤（1）與右格合併 → 位置為標籤格、`uses_fallback=True`。
  - AC-025：`sheet_column_count` 等於作答欄號 → 每個子填空都改用標籤格並標示。
  - AC-026：單題作答格與下一列合併 → 位置為合併範圍左上角。
  - AC-003：平移 5 列 2 欄後，每個位置的 `row` 加 5、`column` 加 2。
  - 右格已有內容（例如上次匯出的答案）→ 位置仍為右格（FR-011）。
  - `QuestionSet` 與其中所有物件都沒有保存題目敘述（以產生器填入的假題目文字搜尋 `repr` 結果）。
- [X] T040 [P] [US3] 撰寫 `write_cells` 單元測試，檔案：tests/unit/test_002_google_sheets_gateway.py（research R-14）：送出
  `POST …/values:batchUpdate`，`valueInputOption` 為 `RAW`，每個 `CellWrite` 對應一個 `'工作表名稱'!A1` 範圍；`writes` 為空時不送出請求；
  403 → `SHEET_ACCESS_DENIED`。同時在 tests/unit/test_002_fake_gateway.py 驗證 `FakeGuidedNotesGateway.write_cells` 會記錄呼叫。

### 實作

- [X] T041 [US3] 依 T039 的結果修正 `_resolve_answer_cell` 與 `_build_question`（若有失敗），檔案：src/quiz_app/services/guided_notes_parser.py（FR-011、FR-015）。
  - **實作結果**：T039 的 10 個測試第一次執行即全部通過（FR-011 已在 T022 實作），不需修改。T039 另補兩個案例：起點列的作答格屬於從上一列開始的合併範圍、欄位順序調換並插入欄與空白列時的位置。
- [X] T042 [US3] 實作 `GoogleSheetsGateway.write_cells`，檔案：src/quiz_app/integrations/google_sheets_gateway.py（research R-14；預留給匯出子功能）：
  以 `asyncio.to_thread` 呼叫 `values:batchUpdate`（`valueInputOption=RAW`），範圍由 `SheetSource.worksheet_title` 與
  `CellPosition.to_a1()` 組成；錯誤依 R-17 對應。本子功能不在任何畫面或 API 中呼叫它。
  - **實作補充**：讀取與寫入共用同一個錯誤對應（`_send`）；寫入遇到 403 時，提示改為「並設為『編輯者』」。

**Checkpoint**: 執行 Phase 關卡指令並回報結果。

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: 成功標準、機敏資料、圖表一致性與文件

- [X] T043 [P] 撰寫 SC-002 變形學習單測試，檔案：tests/unit/test_002_sc_002_variants.py（SC-002、SC-003；憲章原則 V）：範本＋4 份變形（平移、欄位順序調換並插入其他欄、
  題目間插入空白列、題數不同）的題數、題型、子填空數與每個位置 100% 正確。
- [X] T044 [P] 撰寫 SC-001 效能測試，檔案：tests/integration/test_002_sc_001_performance.py（SC-001）：以假 gateway 匯入 50 題（含 10 個題組）的學習單，
  HTTP 往返 < 1 秒、`parse` < 50 毫秒（真實 Google 的 10 秒目標於 quickstart 手動驗證）。
- [X] T045 [P] 撰寫機敏資料測試，檔案：tests/integration/test_002_no_secrets_in_logs.py（憲章原則 II；SC-004）：在 `tmp_path` 建立含標記字串
  `"FAKE-PRIVATE-KEY-MARKER"` 的假金鑰檔並設為 `google_service_account_file`；執行匯入（會得到 `GOOGLE_NOT_CONFIGURED`），
  以 `caplog` 確認 log 與 HTTP 回應都不含標記字串與檔案路徑。
- [X] T046 [P] 撰寫 SC-005 學生存取測試，檔案：tests/integration/test_002_sc_005_student_access.py（SC-005；FR-001、FR-003）：以學生 token
  參數化呼叫兩個端點（含帶有合法 body 的 POST）全部 403，回應不含題目資訊。
- [X] T047 執行 `ruff check .`、`ruff format --check .`、`mypy` 並修正所有問題（憲章原則 VII）。
- [X] T048 更新 README，檔案：README.md（憲章「執行環境與限制」）：新增 `google-auth`、`requests` 相依；`GOOGLE_SERVICE_ACCOUNT_FILE` 說明；
  服務帳戶建立與分享步驟（連結到 002 quickstart）；強調金鑰檔放在專案外、不得進版控。
- [X] T049 啟用 002 的圖表驗證，檔案：scripts/verify_diagrams.py（憲章原則 VIII；research R-20）：`ACTIVE_FEATURES` 改為 `("001", "002")`
  （或改為自動讀取全部 `diagrams/*-class.puml`、`*-component.puml` 與 `specs/*/plan.md`）；執行 `python scripts/verify_diagrams.py`，
  依差異修正程式或更新 `.puml`（並以 `java -jar plantuml.jar -charset UTF-8 "./diagrams/*.puml"` 重新產生 PNG，寬高 ≤ 4096 px），
  直到輸出「圖表與程式一致」。時序圖的呼叫順序由 T019、T031 的整合測試涵蓋。
  - **實作補充**：啟用後不需修改任何圖表；`test_class_diagrams_are_merged_by_class_name` 改為明確傳入 002 類別圖（002 不再是參考圖）。
- [X] T050 依 quickstart 執行手動驗證（需真實服務帳戶，不進版控），結果記錄於 specs/002-guided-notes-import/checklists/quickstart-validation.md（SC-001 ~ SC-005）：
  情境 1 ~ 16 逐項記錄通過／失敗與說明；無法手動重現的 AC-006、AC-023、AC-031 註明由哪個自動化測試涵蓋。
  - **結果**：開發者於 2026-11-25 以真實服務帳戶執行，回報全部通過。原先狀態：紀錄檔已建立；以假 gateway 的預覽伺服器完成的情境已記錄，需要真實服務帳戶與測試用試算表的情境（1 ~ 4、6 ~ 9、16 與 SC-001 的 10 秒目標）待開發者執行後填入。
- [X] T051 最終回報：執行 `python -m pytest`，在 specs/002-guided-notes-import/checklists/test-report.md 記錄指令、通過／失敗數量、AC 與測試函式的對應表
  （每條 AC 至少一個測試）（憲章原則 III、VI）。

**Checkpoint**: 執行 Phase 關卡指令並回報結果。

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup（Phase 1）**：無相依。T004 → T005（同一工具，先寫測試）。
- **Foundational（Phase 2）**：依賴 Setup，**阻擋所有 user story**。T009 完成後才能進行 T013、T014、T015。
- **US1（Phase 3）**：依賴 Foundational。
- **US2（Phase 4）**：依賴 US1 的匯入端點（測試需要先匯入）與 `question_import_panel.js`（T028）。
- **US3（Phase 5）**：解析位置的邏輯在 US1（T022）完成；US3 只補測試、修正與 `write_cells`，依賴 US1。
- **Polish（Phase 6）**：依賴所有 user story 完成；T049 必須在全部程式完成後執行。
- **每個 Phase 結束都要通過 Phase 關卡**（憲章原則 III）。

### User Story Dependencies

```text
Setup ─▶ Foundational ─▶ US1 (P1, MVP) ─▶ US2 (P2) ─▶ US3 (P3) ─▶ Polish
```

### Within Each Phase

- 測試先寫並確認失敗，再實作。
- 順序：domain → parser／gateway → service → controller → `main.py` 組裝 → 前端。
- 同一檔案的任務依編號循序進行：
  - `domain/questions.py`：T009 → T021
  - `scripts/verify_diagrams.py`：T005 → T049
  - `main.py`：T015 → T029
  - `guided_notes_parser.py`：T022 → T041
  - `question_import_service.py`：T023 → T034
  - `question_controller.py`：T025 → T035
  - `google_sheets_gateway.py`：T027 → T042
  - `question_import_panel.js`：T028 → T037
  - `teacher_console_view.js`：T030 → T038
  - `tests/unit/test_002_google_sheets_gateway.py`：T026 → T040
  - `tests/contract/test_002_question_contract.py`：T020 → T032

### Parallel Opportunities

- **Setup**：T002、T003 可平行；T004 可與兩者平行。
- **Foundational**：測試 T006 ~ T008 平行；實作 T009 ~ T012 平行；T009 完成後 T013、T014 平行。
- **US1**：測試 T016 ~ T020、T026 平行；T024、T028 可與後端實作平行。
- **US2**：T031 ~ T033 平行；T036 可與 T034、T035 平行。
- **US3**：T039、T040 平行。
- **Polish**：T043 ~ T046 平行。

---

## Parallel Example: Foundational

```text
Task: "T006 撰寫 domain 模型單元測試，檔案：tests/unit/test_002_question_models.py"
Task: "T007 撰寫錯誤碼單元測試，檔案：tests/unit/test_002_error_codes.py"
Task: "T008 撰寫 QuestionRepository 單元測試，檔案：tests/unit/test_002_question_repository.py"

Task: "T009 實作 domain 模型，檔案：src/quiz_app/domain/questions.py"
Task: "T010 擴充錯誤碼，檔案：src/quiz_app/domain/errors.py"
Task: "T011 實作 QuestionRepository，檔案：src/quiz_app/repositories/question_repository.py"
Task: "T012 定義 gateway 介面，檔案：src/quiz_app/integrations/guided_notes_gateway.py"
```

## Parallel Example: User Story 1

```text
Task: "T016 撰寫 SheetUrl.parse 單元測試，檔案：tests/unit/test_002_sheet_url.py"
Task: "T017 撰寫 GuidedNotesParser 單元測試，檔案：tests/unit/test_002_guided_notes_parser.py"
Task: "T018 撰寫 QuestionImportService 單元測試，檔案：tests/unit/test_002_question_import_service.py"
Task: "T019 撰寫 US1 整合測試，檔案：tests/integration/test_002_us1_import.py"
Task: "T020 撰寫 US1 契約測試，檔案：tests/contract/test_002_question_contract.py"
Task: "T026 撰寫 GoogleSheetsGateway 讀取的單元測試，檔案：tests/unit/test_002_google_sheets_gateway.py"
```

## Parallel Example: User Story 2

```text
Task: "T031 撰寫 US2 整合測試，檔案：tests/integration/test_002_us2_question_list.py"
Task: "T032 補充契約測試，檔案：tests/contract/test_002_question_contract.py"
Task: "T033 撰寫 questionPanelState 的 Node 測試，檔案：tests/frontend/view_state.test.mjs"
```

## Parallel Example: User Story 3

```text
Task: "T039 撰寫 US3 整合測試，檔案：tests/integration/test_002_us3_blank_positions.py"
Task: "T040 撰寫 write_cells 單元測試，檔案：tests/unit/test_002_google_sheets_gateway.py"
```

---

## Implementation Strategy

### MVP First（只做 User Story 1）

1. 完成 Phase 1 Setup 與 Phase 2 Foundational，並通過 Phase 關卡。
2. 完成 Phase 3 US1：老師可貼上網址匯入，看到題數與工作表名稱，錯誤情境都有訊息。
3. **停下來驗證**：通過 Phase 關卡；有服務帳戶時手動執行 quickstart 情境 1、5。

### Incremental Delivery

1. Setup＋Foundational：相依、設定、domain、錯誤碼、假 gateway。
2. US1：匯入（MVP，可展示）。
3. US2：完整題目清單與提醒、重新整理後保留、學生隔離。
4. US3：填空位置完整驗證與預留的寫入方法（為匯出子功能做好準備）。
5. Polish：成功標準、機敏資料、圖表一致性（001＋002）、文件與最終回報。

每一步都必須通過 Phase 關卡，且不得破壞 001 的測試。

---

## Notes

- [P]：不同檔案且不依賴尚未完成的任務。
- 每個任務都標註 FR／AC／SC，以便追溯（憲章原則 VI）。
- 不得在程式、測試、文件、圖表或 log 中寫入真實的服務帳戶金鑰、權杖或真實的服務帳戶 email；測試一律使用
  `quiz-app@example-project.iam.gserviceaccount.com` 這類假值（憲章原則 II）。
- 自動化測試不得連線 Google（憲章原則 III）。
- commit 前確認 `.env` 與任何金鑰檔都未被加入。
- 若實作時發現圖表需要調整，必須同步更新 `.puml`，並以
  `java -jar plantuml.jar -charset UTF-8 "./diagrams/*.puml"` 重新產生 PNG（憲章原則 VIII，1.0.1）。

---

## Phase 7: Convergence（實作與分析時發現的問題，2026-11-25 經開發者同意修正）

- [X] T052 全形數字視同半形：題號「３」「３．０」與子填空標籤「（１）」在比對前做 NFKC 正規化，檔案：src/quiz_app/services/guided_notes_parser.py、tests/unit/test_002_guided_notes_parser.py（FR-009、FR-010；spec Clarifications 2026-11-25；research R-15）
- [X] T053 Google 讀取的 3 個請求共用 10 秒總時限，取得存取權杖的請求另設 5 秒逾時；時限用完時讀取內容回 `SHEET_UNAVAILABLE`、Drive 權限視為不可編輯，檔案：src/quiz_app/integrations/google_sheets_gateway.py、tests/unit/test_002_google_sheets_gateway.py（SC-001；research R-12）
- [X] T054 前端檔案加上 `Cache-Control: no-cache`（靜態檔與頁面；API 不變），避免更新後沿用舊版 JavaScript，檔案：src/quiz_app/main.py、tests/integration/test_002_static_cache.py（research R-21）
