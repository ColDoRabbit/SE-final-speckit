---

description: "子功能 001：使用者角色與組別 — 實作任務清單"
---

# Tasks: 子功能 001：使用者角色與組別

**Input**: `specs/001-user-roles-groups/` 的設計文件
**Prerequisites**: [plan.md](./plan.md)、[spec.md](./spec.md)、[research.md](./research.md)、
[data-model.md](./data-model.md)、[contracts/http-api.md](./contracts/http-api.md)、
[contracts/websocket.md](./contracts/websocket.md)、[quickstart.md](./quickstart.md)、`diagrams/*.puml`

**Tests**: 依憲章原則 III，每個功能都要有至少一個正常案例與一個邊界案例的自動化測試，因此本清單包含
測試任務。測試先寫、先確認失敗，再實作。整合測試的函式名稱以 AC 編號開頭（例如
`test_ac_022_three_tabs_same_group_count_three`）。

**Traceability**: 依憲章原則 VI，每個任務在描述最後以括號標註對應的 FR／AC／SC；純基礎建設任務標註
`Setup` 或其支援的需求。

**Organization**: 任務依 user story 分組；US1＝老師建立活動（P1），US2＝學生加入（P2），
US3＝老師查看人數（P3）。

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

前端的 `node --test` 測試由 `tests/frontend/test_node_suite.py`（T004）自動執行，不需另外下指令
（憲章原則 III「單一、已文件化的指令」）。

---

## Phase 1: Setup（共用基礎）

**Purpose**: 建立專案、相依套件與設定檔

- [X] T001 建立專案設定，檔案：pyproject.toml（Setup）。內容如下：
  - 套件名 `quiz_app`，採 src layout，`requires-python = ">=3.11"`。
  - runtime 相依：`fastapi`、`uvicorn[standard]`、`pydantic-settings`。
  - `[project.optional-dependencies] dev`：`pytest`、`httpx`、`ruff`、`mypy`。
  - `[tool.pytest.ini_options]`：`testpaths = ["tests"]`。
  - `[tool.ruff]`：`line-length = 100`。
  - `[tool.mypy]`：`strict = true`、`files = ["src"]`。

  完成後依 quickstart.md 建立 `.venv` 並執行 `python -m pip install -e ".[dev]"`，確認
  `python -m pytest` 可執行（0 個測試）。
- [X] T002 [P] 建立 `.env.example`，內容為 `TEACHER_PASSCODE=CHANGE_ME`、`APP_HOST=127.0.0.1`、
  `APP_PORT=8000`，每行上方附繁體中文註解；並在 `.gitignore` 補上 `.venv/`、`__pycache__/`、
  `.pytest_cache/`、`.mypy_cache/`、`.ruff_cache/`（保留既有的 `.env`、`plantuml.jar`）。
  檔案：.env.example、.gitignore（Setup；憲章原則 II）
- [X] T003 [P] 建立套件骨架，檔案：src/quiz_app/**/__init__.py（Setup）。內容如下：
  - `src/quiz_app/__init__.py`，以及子套件 `domain/`、`services/`、`repositories/`、`realtime/`、
    `api/`、`infra/`、`integrations/` 的 `__init__.py`。
  - `src/quiz_app/integrations/__init__.py` 的 docstring 註明：預留給後續 Google Sheets 子功能的
    `GuidedNotesGateway`，解析時依內容標記定位（research R-11、憲章原則 V）。
  - 空目錄 `tests/unit/`、`tests/integration/`、`tests/contract/`、`tests/frontend/`、`scripts/`。
- [X] T004 建立前端測試的 pytest 包裝，檔案：tests/frontend/test_node_suite.py（Setup；憲章原則 III「單一、已文件化的指令」）
  - 以 `shutil.which("node")` 找 Node.js；找不到，或 `node --version` 低於 22.12 時，以
    `pytest.fail` 顯示繁體中文訊息（例如「找不到 Node.js 22.12 以上版本，無法執行前端測試」），不得略過。
  - 收集 `tests/frontend/*.test.mjs`；沒有任何測試檔時以 `pytest.skip("尚無前端測試")` 標示（Setup 階段）。
  - 以 `subprocess.run(["node", "--test", *files], capture_output=True, text=True)` 執行；結束代碼
    非 0 時以 `pytest.fail` 附上 node 的完整輸出。
  - 完成後 `python -m pytest` 即可同時執行後端與前端測試。

**Checkpoint**: 執行 Phase 關卡指令並回報結果。

---

## Phase 2: Foundational（所有 user story 的前置條件）

**Purpose**: 領域模型、儲存庫、身分與授權、錯誤格式、即時通訊骨架與共用前端模組

**⚠️ CRITICAL**: 本 Phase 完成前不得開始任何 user story

### Tests for Foundational

> 先建立測試夾具（T005），再寫測試並確認失敗，最後實作下方對應的模組

- [X] T005 建立測試夾具，檔案：tests/conftest.py（憲章原則 III；research R-09）
  - `FakeClock`：`now()`、`monotonic()`、`advance(seconds)`。
  - `app` 與 `client` 夾具：在夾具**執行時**才匯入 `create_app`（T032 完成前會失敗，屬於預期的「先失敗」
    狀態），以 `Settings(teacher_passcode="test-pass")` 與 FakeClock 建立；WebSocket auth 逾時設 0.2 秒。
  - 輔助函式：
    - `teacher_token(client)`、`student_token(client)`：直接透過 `SessionStore` 建立，讓各 story 可獨立測試。
    - `seed_activity(container, group_names, status=PREPARING)`：直接寫入 `ActivityRepository`。
    - `auth_header(token)`。
- [X] T006 [P] 撰寫 `InputValidator` 單元測試，檔案：tests/unit/test_input_validator.py（FR-005、FR-006、FR-016）
  - **正常案例**：3 個組別；20 字的組別名稱；`"042917"`；暱稱 `"小明"`。
  - **邊界案例**：
    - 2 組與 20 組通過，1 組與 21 組失敗。
    - 名稱「去除前後空白後 1～20 字」：21 字失敗，全空白失敗，`" 第一組 "` 正規化為 `"第一組"`。
    - `"Team A"` 與 `"team a"` 判定為重複，且 `field` 為 `group_names[1]`。
    - `"42917"` 與 `"abcdef"` 失敗。
    - 暱稱為空字串時失敗，20 字通過、21 字失敗。
    - 相同暱稱**不會**產生錯誤。
- [X] T007 [P] 撰寫領域模型單元測試，檔案：tests/unit/test_models.py（FR-007、FR-010、FR-012、FR-015、FR-017）
  - `Activity.is_joinable()`：`PREPARING`、`IN_PROGRESS` 為 True，`ENDED` 為 False。
  - `is_group_locked()`：只有 `IN_PROGRESS` 為 True。
  - `end()`：設為 `ENDED` 並使 `version` 加 1；已是 `ENDED` 時再呼叫不變。
  - `find_group_by_name()`：不分大小寫且去除前後空白。
  - `Participant.is_online()`：`now - last_seen == 30.0` 為 True、`30.001` 為 False，`left_at` 有值時
    為 False。
  - `GroupRosterEntry.from_activity()`：包含 0 人組、依建立順序、暱稱依 `joined_at` 排序、允許重複。
- [X] T008 [P] 撰寫 `RoleGuard` 單元測試，檔案：tests/unit/test_role_guard.py（FR-013、FR-014）
  - `require_session(None)` 與無效 token 都丟出 `UNAUTHENTICATED`（401）。
  - `require_teacher` 收到學生 token 時丟出 `FORBIDDEN`（403，訊息「權限不足。」）。
  - 收到老師 token 時回傳 Session。
- [X] T009 [P] 撰寫 `ConnectionHub` 單元測試（使用假的 websocket 物件），檔案：tests/unit/test_connection_hub.py（FR-019、FR-022）
  - 依 `Audience.role`、`activity_id`（學生依 `ParticipantRegistry` 判定，老師一律符合）、
    `session_token` 篩選。
  - 同一連線依發布順序收到事件。
  - 傳送失敗的連線被移除，且不影響其他連線。
- [X] T010 [P] 撰寫 `MessageRouter` 單元測試，檔案：tests/unit/test_message_router.py（FR-012；research R-03）
  - 已註冊的 `"heartbeat"` 處理器會被呼叫並收到 session。
  - 未註冊的 type 回傳 `{"type":"error","payload":{"code":"UNKNOWN_MESSAGE",...}}` 給該 session。
- [X] T011 [P] 撰寫 `RealtimeGateway` 整合測試，檔案：tests/integration/test_realtime_gateway.py（FR-019；contracts/websocket.md）
  - 有效 token 的 `auth` 收到 `auth.ok`（含 role）。
  - 無效 token 以關閉代碼 4401 關閉。
  - 逾時未送 `auth` 以 4401 關閉（`auth_timeout_seconds` 設為 0.2 秒）。
  - 非 JSON 信封以 4400 關閉。
  - `add_snapshot_provider` 註冊的快照在 `auth.ok` 之後依序送出。
- [X] T012 [P] 撰寫錯誤格式契約測試，檔案：tests/contract/test_error_format.py（SC-006；憲章原則 I；contracts/http-api.md 錯誤格式）
  - 缺少必填欄位時回 422、`code = "INVALID_REQUEST"`，`message` 為繁體中文且列出欄位。
  - 所有錯誤回應都符合 `{"error":{"code","message","details"}}`。
  - 未預期例外回 500 `INTERNAL_ERROR`，回應中不含堆疊資訊。
- [X] T013 [P] 撰寫 `tab_identity.js` 的 Node 測試（以假的 storage 與假的 BroadcastChannel 注入），檔案：tests/frontend/tab_identity.test.mjs（FR-019；research R-01）
  - 已存在的 token 在「重新載入」（同一個 storage）後仍保留。
  - 其他分頁回應「i-have」時清除 token。
  - 無人回應時保留 token。
  - 回應其他分頁的詢問。
- [X] T014 [P] 撰寫 `realtime_client.js` 的 Node 測試（以假的 WebSocket 與假計時器注入），檔案：tests/frontend/realtime_client.test.mjs（FR-022；contracts/websocket.md）
  - 第一則送出的訊息是 `auth`。
  - 依 `type` 分派給處理器。
  - `version` 以 `activity_id` 為鍵分別記錄：同一 `activity_id` 中 `version` 小於或等於已知版本的
    `activity.state_changed` 被忽略。
  - 不同 `activity_id` 的事件即使 `version` 較小也會處理（例如舊活動 v2 之後的新活動 v1）。
  - 啟用 heartbeat 時每 10 秒送出。
  - 收到 4401 時呼叫清除身分的回呼。

### Implementation for Foundational

- [X] T015 [P] 實作 `Clock` 與 `SystemClock`，檔案：src/quiz_app/infra/clock.py（憲章原則 IV；research R-05）
  - `Clock` 為 Protocol，提供 `now() -> datetime`（UTC，aware）與 `monotonic() -> float`。
  - `SystemClock` 以 `datetime.now(timezone.utc)` 與 `time.monotonic()` 實作（類別圖 `Clock <|.. SystemClock`）。
- [X] T016 [P] 實作 `Settings`，檔案：src/quiz_app/infra/settings.py（FR-002；憲章原則 II；research R-06）
  - 使用 `pydantic-settings` 的 `BaseSettings`，`env_file = ".env"`。
  - 欄位：`teacher_passcode: str | None = None`、`app_host: str = "127.0.0.1"`、`app_port: int = 8000`。
  - `validate_app_host`：以 `@field_validator("app_host")` 裝飾的 classmethod，名稱與類別圖一致（不以 `_`
    開頭，因為 pydantic 會把底線開頭的類別屬性當成私有屬性而略過驗證器）；只接受 `127.0.0.1`、
    `localhost`、`::1`，否則丟出含繁體中文說明的錯誤。
  - `__repr__` 與 log 不得輸出 `teacher_passcode`。
- [X] T017 [P] 實作列舉，檔案：src/quiz_app/domain/enums.py（FR-001、FR-015）
  - `Role`：`TEACHER`、`STUDENT`。
  - `ActivityStatus`：`PREPARING`、`IN_PROGRESS`、`ENDED`。
  - 兩者都是 `StrEnum`，值與名稱相同。
- [X] T018 [P] 實作錯誤類別，檔案：src/quiz_app/domain/errors.py（憲章原則 I；contracts/http-api.md 錯誤碼）
  - `ValidationError`：dataclass，欄位 `field: str`、`message: str`。
  - `ErrorCode`：`StrEnum`，列出 contracts 錯誤碼表全部 15 個代碼，再加上 `UNKNOWN_MESSAGE`，與類別圖
    完全一致。
  - `DomainError(Exception)`：屬性 `code: ErrorCode`、`message: str`、`http_status: int`、
    `details: list[ValidationError]`。
  - 唯一的建立方式為 classmethod `DomainError.of(code, details=None)`（類別圖已列出）：依 `code` 查私有
    對照表 `_ERROR_SPECS: dict[ErrorCode, tuple[int, str]]` 取得 HTTP 狀態與固定的繁體中文 `message`，
    與 contracts 錯誤碼表完全一致；個別欄位的說明（例如「請輸入暱稱。」、找不到的組別名稱）放在
    `details`。不得另外提供每個錯誤碼一個的工廠方法。
- [X] T019 實作領域模型（依賴 T017），檔案：src/quiz_app/domain/models.py（FR-003、FR-004、FR-007、FR-009、FR-010、FR-012、FR-015 ~ FR-017；data-model.md）
  - `Session`：`token: str`、`role: Role`、`created_at: datetime`。
  - `Group`：`group_id: str`（UUID4）、`name: str`。
  - `Activity`：
    - 欄位：`activity_id`（UUID4）、`join_code`（6 碼數字字串）、`status`（初始 `PREPARING`）、
      `version`（初始 1）、`created_at`、`groups: list[Group]`。
    - 方法：`find_group_by_name`、`is_joinable`、`is_group_locked`、`end`（ENDED 且 version+1，已
      ENDED 時不動作）、`to_state_payload() -> {activity_id, join_code, status, version}`。
  - `Participant`：
    - 欄位：`session_token`、`nickname`、`activity_id`、`group_id`、`joined_at`（首次與每次重新加入時
      更新）、`last_seen: float`（monotonic）、`left_at: datetime | None`。
    - `is_online(now_monotonic, timeout_seconds)`：`left_at is None` 且
      `now_monotonic - last_seen <= timeout_seconds`。
  - `GroupRosterEntry`：
    - 欄位：`group_id`、`name`、`online_count`、`member_nicknames`。
    - 靜態方法 `from_activity(activity, online_participants) -> list[GroupRosterEntry]`：依組別建立順序
      列出（含 0 人組），暱稱依 `joined_at` 排序，允許重複。
  - 不得有模組層級的業務函式（research R-10）。
- [X] T020 [P] 實作 `InputValidator`（依賴 T018），檔案：src/quiz_app/services/input_validator.py（FR-005、FR-006、FR-016）
  - 常數：`MIN_GROUPS = 2`、`MAX_GROUPS = 20`、`MAX_NAME_LENGTH = 20`。
  - `normalize_name()`：去除前後空白。
  - `validate_group_names()`：
    - 組別數 2～20。
    - 每個名稱「去除前後空白後 1～20 字」。
    - 不分大小寫不重複，重複時 `field` 為 `group_names[i]`、訊息為「組別名稱「X」重複。」。
  - `validate_join_code()`：必須符合 `^\d{6}$`。
  - `validate_nickname()`：「去除前後空白後 1～20 字」，**不**檢查重複。
  - 所有方法回傳 `list[ValidationError]`，訊息為繁體中文。
- [X] T021 [P] 實作 `SessionStore`，檔案：src/quiz_app/repositories/session_store.py（FR-019）
  - `create(role)`：以 `secrets.token_urlsafe(32)` 產生 token，存入 `dict[str, Session]` 並回傳 Session。
  - `get(token)`：找不到時回傳 None。
  - 不得記錄 token。
- [X] T022 [P] 實作 `ActivityRepository`，檔案：src/quiz_app/repositories/activity_repository.py（FR-003、FR-004；data-model.md 儲存庫）
  - 方法：`save_activity`、`find_activity_by_join_code`、`find_activity_by_id`、`used_join_codes`。
  - `find_current_activity()`：回傳唯一一個 `status != ENDED` 的活動，沒有則回傳 None。
  - 內部結構：`dict[activity_id, Activity]`、`dict[join_code, activity_id]`、`set[str]`（用過的代碼）。
- [X] T023 [P] 實作 `ParticipantRegistry`，檔案：src/quiz_app/repositories/participant_registry.py（FR-009）
  - 方法：`find_by_session(token)`、`save(participant)`、`list_by_activity(activity_id)`。
  - 內部為 `dict[session_token, Participant]`。
- [X] T024 實作 `RoleGuard`（依賴 T018、T021），檔案：src/quiz_app/services/role_guard.py（FR-013、FR-014）
  - `require_session(token: str | None) -> Session`：無 token 或無效 token 時丟出 `UNAUTHENTICATED`。
  - `require_teacher(token) -> Session`：角色不是老師時丟出 `FORBIDDEN`。
- [X] T025 [P] 實作即時事件型別（依賴 T017），檔案：src/quiz_app/realtime/events.py（FR-022；research R-03）
  - `EventType`（StrEnum）：`ROSTER_UPDATED = "roster.updated"`、
    `ACTIVITY_STATE_CHANGED = "activity.state_changed"`、`ERROR = "error"`。
  - `ServerEvent`：dataclass，欄位 `type`、`payload`，提供 `to_message() -> dict[str, object]`
    （回傳 `{"type": ..., "payload": ...}`，類別圖已列出）。
  - `Audience`：dataclass，`activity_id`、`role`、`group_id`、`session_token` 皆為 Optional。
  - `EventPublisher`：Protocol，`publish(event, audience) -> None`。
  - 型別別名：`MessageHandler = Callable[[Session, dict[str, object]], None]`、
    `SnapshotProvider = Callable[[Session], list[ServerEvent]]`（不在圖表比對範圍，research R-10）。
- [X] T026 實作 `ConnectionHub`（依賴 T023、T025），檔案：src/quiz_app/realtime/connection_hub.py（FR-019、FR-022；contracts/websocket.md Audience）
  - `register(session, websocket)` 與 `unregister(session, websocket)`。
  - `publish(event, audience)` 為**同步**方法：依 contracts 的 Audience 規則篩選連線後，把訊息放進
    每條連線的 `asyncio.Queue`；每條連線有一個傳送 task 依序送出。
  - 傳送失敗時移除該連線。
- [X] T027 [P] 實作 `MessageRouter`（依賴 T025），檔案：src/quiz_app/realtime/message_router.py（FR-012；research R-03）
  - `register(message_type, handler)`。
  - `dispatch(session, message)`：依 `message["type"]` 分派。
  - 未註冊的 type 以 hub 對該 `session_token` 推播 `error`（`UNKNOWN_MESSAGE`，「無法辨識的訊息類型。」）。
- [X] T028 實作 `RealtimeGateway` 類別與 `/ws` 端點（依賴 T021、T026、T027），檔案：src/quiz_app/realtime/gateway.py（FR-019；contracts/websocket.md）
  - 公開成員與類別圖一致：`auth_timeout_seconds: float = 5`（建構參數可覆寫）、
    `add_snapshot_provider(provider)`、`handle(websocket)`。
  - `handle` 流程：
    - 接受連線後在 `auth_timeout_seconds` 內等待 `auth`；token 無效或逾時以 4401 關閉，非合法 JSON
      信封以 4400 關閉。
    - 驗證成功：送出 `auth.ok {role}`，呼叫 `hub.register`，再依序呼叫已註冊的 snapshot provider 送出
      初始快照。
    - 之後把每則訊息交給 `MessageRouter.dispatch`；斷線時 `hub.unregister`。
  - 斷線**不改變**在線狀態（research R-04）。
- [X] T029 實作錯誤處理器（依賴 T018），檔案：src/quiz_app/api/error_handlers.py（SC-006；憲章原則 I；contracts/http-api.md 錯誤格式）
  - `DomainError` 依 `http_status` 回傳 `{"error":{"code","message","details"}}`。
  - `RequestValidationError` 轉為 422 `INVALID_REQUEST`，以繁體中文列出欄位。
  - 其他例外回 500 `INTERNAL_ERROR`：完整錯誤只寫入伺服器 log，log 中不得出現通行碼與 token。
- [X] T030 實作 Pydantic 模型（依賴 T017），檔案：src/quiz_app/api/schemas.py（FR-002、FR-003、FR-006、FR-010；contracts/http-api.md）
  - 請求模型：`TeacherLoginRequest{passcode: str，min_length=1}`、
    `CreateActivityRequest{group_names: list[str], confirm_end_current: bool = False}`、
    `JoinRequest{join_code: str, group_name: str, nickname: str}`。
  - 回應模型：`SessionResponse`、`ActivityStateView`、`ActivityView`、`GroupView`、`RosterGroupView`、
    `RosterView`、`JoinableGroupsView`、`JoinResponse`、`MeResponse`。
  - 欄位名稱與型別完全依 contracts。
- [X] T031 實作相依注入（依賴 T024），檔案：src/quiz_app/api/deps.py（FR-014、FR-019）
  - 從 `Authorization: Bearer <token>` 取出 token（格式不符視為沒有 token）。
  - 提供 FastAPI dependencies：`get_container`、`current_session`（require_session）、
    `teacher_session`（require_teacher）、`student_session`（非學生丟 `FORBIDDEN`）。
- [X] T032 實作 `create_app`（依賴 T015 ~ T031），檔案：src/quiz_app/main.py（Setup；plan.md 結構）
  - 簽名：`create_app(settings: Settings | None = None, clock: Clock | None = None) -> FastAPI`。
  - 建立 `AppContainer`（各 store、service、hub、router、gateway），放在 `app.state.container`。
  - 註冊錯誤處理器，掛載 `/static`。
  - 頁面路由 `/`、`/teacher`、`/student` 回傳 `static/` 中對應的 HTML。
  - 以 `RealtimeGateway.handle` 掛上 `/ws`。
  - 預留 lifespan，供 US3 啟停 `PresenceSweeper`。
- [X] T033 實作啟動入口（依賴 T032），檔案：src/quiz_app/__main__.py（Setup；research R-05、R-06）
  - 載入 `Settings`；設定錯誤時以繁體中文印出原因並以非零代碼結束。
  - 以 `uvicorn.run(create_app(settings), host=settings.app_host, port=settings.app_port, workers=1)` 啟動。
- [X] T034 [P] 實作 `api_client.js`，檔案：src/quiz_app/static/js/api_client.js（憲章原則 I；FR-019）
  - ES module，以 `fetch` 包裝；自動帶入 `TabIdentity` 的 Bearer token。
  - 解析統一錯誤格式並回傳 `{ok, status, data, error}`。
  - `showError(element, error)`：顯示 `error.message`，有 `details` 時逐項列出。
  - 網路錯誤顯示「無法連線到伺服器」，不得無訊息失敗。
- [X] T035 [P] 實作 `tab_identity.js`，讓 T013 通過，檔案：src/quiz_app/static/js/tab_identity.js（FR-019；research R-01）
  - ES module，提供 `getToken`、`setToken`、`clearToken`、`init({storage, channelFactory, waitMs})`。
  - `init` 以 `BroadcastChannel("tab-identity")` 送出 `{kind:"who-has", token}`；300 ms 內收到
    `{kind:"i-have"}` 則清除 token。
  - 同時回應其他分頁的詢問。
  - 匯入模組時不得直接存取 DOM 或 `window`。
- [X] T036 [P] 實作 `realtime_client.js`，讓 T014 通過，檔案：src/quiz_app/static/js/realtime_client.js（FR-012、FR-022；contracts/websocket.md）
  - ES module，`createRealtimeClient({url, token, heartbeat, handlers, socketFactory, timers})`。
  - 連線後先送 `auth`；`heartbeat=true` 時每 10 秒送 `heartbeat`。
  - 依 `type` 分派；以 `Map<activity_id, version>` 記錄版本，`activity.state_changed` 只處理同一活動
    中較新的版本。
  - 關閉代碼 4401 時呼叫 `onAuthFailed`。
  - 4400／1000／1001 時每 2 秒重連，最多 5 次，之後呼叫 `onDisconnected`（畫面顯示「與伺服器的連線中斷」）。
- [X] T037 [P] 建立共用樣式，檔案：src/quiz_app/static/css/app.css（Setup）
  - 至少包含錯誤訊息、表單、組別列表表格、「權限不足」提示的樣式。

**Checkpoint**: 執行 Phase 關卡指令並回報結果；T006 ~ T014 全部通過後才可開始 user story。

---

## Phase 3: User Story 1 — 老師建立活動並設定組別（Priority: P1）🎯 MVP

**Goal**: 老師以通行碼進入、建立含 2～20 組的活動並取得 6 碼活動代碼；已有未結束的活動時，需確認才會
結束舊活動並推播通知。

**Independent Test**: 只完成本 story 時，老師可在瀏覽器進入 `/teacher`、建立活動並看到代碼與組別；
`tests/integration/test_us1_teacher_activity.py` 與 `tests/frontend/view_state.test.mjs` 全部通過。

### Tests for User Story 1

- [X] T038 [P] [US1] 撰寫 `AuthService` 老師進入的單元測試，檔案：tests/unit/test_auth_service.py（FR-002；AC-008）
  - 正確通行碼回傳 `TEACHER` Session。
  - 錯誤通行碼丟出 `WRONG_PASSCODE`。
  - `teacher_passcode` 為 None 或空字串時丟出 `PASSCODE_NOT_CONFIGURED`。
- [X] T039 [P] [US1] 撰寫 `ActivityService` 建立活動的單元測試（使用假 publisher 與可控制的亂數），檔案：tests/unit/test_activity_service.py（FR-003、FR-004、FR-005、FR-022；AC-005、AC-027、AC-029）
  - 正常建立：`PREPARING`、`version` 為 1、3 個組別。
  - 代碼一律為 6 碼數字；與已用代碼碰撞時會重抽；連續 50 次碰撞時丟出 `INTERNAL_ERROR`。
  - 有未結束的活動且 `confirm_end_current=False` 時丟出 `CONFIRM_END_REQUIRED`，舊活動狀態與
    `version` 不變。
  - `confirm_end_current=True` 時：舊活動變為 `ENDED` 且 `version` 加 1，並以
    `Audience(activity_id=舊活動)` 發布一則 `activity.state_changed`。
  - 已確認但組別驗證失敗時丟出 `INVALID_GROUPS`，且舊活動**未**結束。
  - `get_current_activity`：沒有活動時回傳 None，有活動時回傳該活動。
- [X] T040 [P] [US1] 撰寫 US1 整合測試，檔案：tests/integration/test_us1_teacher_activity.py（FR-002 ~ FR-005；AC-005 ~ AC-008、AC-027、AC-029）
  - `test_ac_008_wrong_passcode_rejected`
  - `test_passcode_not_configured_returns_503`
  - `test_ac_005_create_activity_three_groups`
  - `test_ac_006_duplicate_group_names_rejected`
  - `test_ac_007_single_group_rejected`
  - `test_ac_027_confirmed_create_ends_old_activity`
  - `test_ac_029_unconfirmed_create_keeps_in_progress_activity`：以 `seed_activity` 建立 `IN_PROGRESS` 的活動。
  - `test_current_activity_null_then_present`
- [X] T041 [P] [US1] 撰寫 US1 契約測試，檔案：tests/contract/test_us1_contract.py（FR-002 ~ FR-004；SC-006；contracts/http-api.md）
  - 驗證下列端點的狀態碼與欄位名稱：`POST /api/sessions/teacher`（201／401／422／503）、
    `GET /api/teacher/activity`、`POST /api/teacher/activities`（201／409／422）。
  - `join_code` 符合 `^\d{6}$`。
- [X] T042 [P] [US1] 撰寫老師畫面狀態判斷的 Node 測試，檔案：tests/frontend/view_state.test.mjs（FR-003、FR-013；AC-004）
  - `teacherPageState(status, body)`：
    - **正常案例**：200 且有活動時回傳 `"activity"`。
    - **邊界案例**：200 且 `activity: null` 時回傳 `"empty"`；403 時回傳 `"forbidden"`；401 時回傳
      `"redirect_login"`；其他狀態碼回傳 `"error"`。

### Implementation for User Story 1

- [X] T043 [US1] 實作 `AuthService.enter_as_teacher(passcode)`（依賴 T016、T021），檔案：src/quiz_app/services/auth_service.py（FR-001、FR-002；AC-008）
  - 通行碼未設定時丟出 `PASSCODE_NOT_CONFIGURED`。
  - 以 `secrets.compare_digest` 比對；不符時丟出 `WRONG_PASSCODE`。
  - 符合時以 `SessionStore.create(Role.TEACHER)` 建立 Session。
- [X] T044 [US1] 實作 `ActivityService`（依賴 T019、T020、T022、T025），檔案：src/quiz_app/services/activity_service.py（FR-003 ~ FR-005、FR-022；AC-005 ~ AC-007、AC-027、AC-029）
  - `create_activity(session, group_names, confirm_end_current)` 依下列順序處理：
    1. `find_current_activity()`。
    2. 有未結束活動且未確認時丟出 `CONFIRM_END_REQUIRED`。
    3. `validate_group_names()`，有錯誤時丟出 `INVALID_GROUPS(details)`。
    4. `_generate_unique_join_code()`（類別圖中的私有方法 `- generate_unique_join_code`）：
       `secrets.randbelow(10**6)` 補零成 6 碼，避開 `used_join_codes()`，
       最多重試 50 次。**在結束舊活動之前**產生，代碼產生失敗時舊活動不受影響（實作時調整順序，
       已同步時序圖）。
    5. 有舊活動時呼叫 `old.end()`，並發布
       `ServerEvent(ACTIVITY_STATE_CHANGED, old.to_state_payload())` 給 `Audience(activity_id=old.activity_id)`。
    6. `save_activity()`。
  - `get_current_activity(session)`。
  - 方法為同步且不含 `await`，讀取與寫入之間不得插入 `await`；不使用 `asyncio.Lock`（research R-05）。
- [X] T045 [US1] 實作 `POST /api/sessions/teacher`（依賴 T030、T043），檔案：src/quiz_app/api/auth_controller.py（FR-001、FR-002；AC-008）
  - 成功回傳 201 `{token, role}`；錯誤依 contracts 回傳。
- [X] T046 [US1] 實作老師活動 API（依賴 T031、T044），檔案：src/quiz_app/api/activity_controller.py（FR-003、FR-014；AC-005、AC-027、AC-029）
  - `GET /api/teacher/activity` 回傳 `{activity: ActivityView | null}`。
  - `POST /api/teacher/activities` 回傳 201 `{activity}`。
  - 兩者都使用 `teacher_session` dependency。
- [X] T047 [US1] 掛載 US1 路由（依賴 T045、T046），檔案：src/quiz_app/main.py（FR-001、FR-003）
  - 在 `create_app` 中 `include_router` AuthController 與 ActivityController。
- [X] T048 [P] [US1] 實作 `view_state.js` 的 `teacherPageState`，讓 T042 通過，檔案：src/quiz_app/static/js/view_state.js（FR-003、FR-013；AC-004）
  - ES module，純函式，不得存取 DOM 或 `window`。
- [X] T049 [P] [US1] 實作角色進入畫面，檔案：src/quiz_app/static/index.html、src/quiz_app/static/js/role_entry_view.js（FR-001、FR-002、FR-019；AC-008）
  - 頁面載入先呼叫 `TabIdentity.init()`。
  - 提供「老師」「學生」兩個選項；選老師時顯示通行碼輸入框。
  - 送出後 `POST /api/sessions/teacher`：成功時 `setToken` 並導向 `/teacher`；失敗時以 `showError` 顯示訊息。
  - 「學生」按鈕先保留，於 T064 實作。
- [X] T050 [US1] 實作老師管理畫面的活動部分（依賴 T048），檔案：src/quiz_app/static/teacher.html、src/quiz_app/static/js/teacher_console_view.js（FR-003、FR-013；AC-004、AC-005、AC-027、AC-029）
  - 載入時先 `TabIdentity.init()`，再 `GET /api/teacher/activity`，依 `teacherPageState()` 的結果顯示：
    - `"redirect_login"`：清除 token 並回到 `/`。
    - `"forbidden"`：只顯示「權限不足」，不渲染任何活動元素。
    - `"empty"`：顯示建立表單。
    - `"activity"`：顯示活動代碼與組別。
    - `"error"`：以 `showError` 顯示訊息。
  - 建立表單以多行文字框輸入組別（一行一組）。
  - 已有未結束活動時，先以 `confirm("目前活動將結束，是否繼續？")` 詢問：取消則不送出；確認則送出
    `confirm_end_current=true`。
  - 錯誤以 `showError` 列出 `details`。

**Checkpoint**: 執行 Phase 關卡指令並回報結果；手動執行 quickstart 情境 1、2、10、11 的老師端部分。

---

## Phase 4: User Story 2 — 學生選擇組別進入活動（Priority: P2）

**Goal**: 學生取得分頁身分，以活動代碼、暱稱與組別加入；可在準備中換組、按下離開、透過 WebSocket 送
heartbeat；活動結束時 5 秒內收到通知。學生無法使用任何老師功能。

**Independent Test**: 以 `seed_activity` 建立活動後，`tests/integration/test_us2_*.py` 與
`tests/frontend/view_state.test.mjs` 全部通過；瀏覽器中學生可從 `/student` 加入並看到等待畫面。

### Tests for User Story 2

- [X] T051 [P] [US2] 撰寫 `MembershipService` 加入流程的單元測試（FakeClock、假 publisher），檔案：tests/unit/test_membership_service.py（FR-006 ~ FR-009、FR-015 ~ FR-017、FR-021；AC-001、AC-002、AC-009、AC-010、AC-015 ~ AC-017、AC-019、AC-020、AC-028）
  - 依 contracts 的 7 步驟順序丟出對應錯誤碼。
  - 正常加入。
  - 同一 token 重新加入同組不新增紀錄，且 `joined_at` 更新（FR-009）。
  - `PREPARING` 可換組；`IN_PROGRESS` 換組丟出 `GROUP_LOCKED`。
  - `IN_PROGRESS` 時離開後重新加入：其他組丟出 `GROUP_LOCKED`，原組成功。
  - `IN_PROGRESS` 可加入；`ENDED` 丟出 `ACTIVITY_ENDED`。
  - 相同暱稱可加入。
  - `leave` 設定 `left_at` 且可重複呼叫；重新加入時清除 `left_at`。
  - `heartbeat` 更新 `last_seen` 並回傳活動狀態；未加入時回傳 None。
  - `get_participant`。
- [X] T052 [US2] 撰寫 `AuthService.enter_as_student` 的單元測試，檔案：tests/unit/test_auth_service.py（FR-001、FR-019）
  - 每次呼叫都回傳**不同**的 token，角色為 `STUDENT`。
  - 檔案與 T038 相同，需在 T038 之後撰寫。
- [X] T053 [P] [US2] 撰寫 US2 加入流程整合測試，檔案：tests/integration/test_us2_student_join.py（FR-006 ~ FR-009、FR-015 ~ FR-017、FR-021；AC-001、AC-002、AC-009、AC-010、AC-015 ~ AC-017、AC-019、AC-020、AC-028）
  - `test_ac_001_join_existing_group`
  - `test_ac_002_missing_group_rejected`
  - `test_ac_009_unknown_group_rejected`
  - `test_ac_010_wrong_join_code_rejected`
  - `test_ac_010_malformed_join_code_rejected`
  - `test_ac_015_join_in_progress_activity`
  - `test_ac_016_join_ended_activity_rejected`
  - `test_ac_017_empty_nickname_rejected`
  - `test_ac_019_switch_group_while_preparing`
  - `test_ac_020_switch_group_while_in_progress_rejected`
  - `test_ac_028_duplicate_nickname_allowed`
  - `test_refresh_keeps_identity_via_sessions_me`
  - `test_leave_is_idempotent`
  - `test_groups_list_for_join_code`
- [X] T054 [P] [US2] 撰寫存取控制整合測試，檔案：tests/integration/test_us2_access_control.py（FR-013、FR-014、FR-019；AC-004、AC-011、AC-023；SC-005）
  - `test_ac_004_student_token_cannot_read_teacher_activity`：回 403，且 body 不含 `activity`。
  - `test_ac_011_student_cannot_create_activity`：回 403，且不會建立活動。
  - `test_ac_023_teacher_tab_does_not_grant_student_tab`：同時持有老師與學生 token，學生 token 仍為 403。
  - `test_teacher_page_shell_contains_no_activity_data`
  - `test_protected_endpoint_rejects_unauthorized`：以 `pytest.mark.parametrize` 涵蓋到 US2 為止的**所有**
    受保護端點（憲章原則 IV），每個端點各兩個案例：
    | 端點 | 沒有 token | 錯誤角色 |
    |------|------------|----------|
    | `GET /api/teacher/activity` | 401 `UNAUTHENTICATED` | 學生 token → 403 `FORBIDDEN` |
    | `POST /api/teacher/activities` | 401 | 學生 token → 403 |
    | `GET /api/activities/{join_code}/groups` | 401 | 老師 token → 403 |
    | `POST /api/join` | 401 | 老師 token → 403 |
    | `POST /api/leave` | 401 | 老師 token → 403 |
    | `GET /api/sessions/me` | 401 | （不限角色，只測無效 token → 401） |
  - 斷言所有 403 回應的 body 都不含活動或組別資料。
  - `/ws` 的未授權案例由 T011 涵蓋；roster 端點的案例於 US3 的 T069 補上（該端點在 US3 才建立）。
- [X] T055 [P] [US2] 撰寫 US2 即時通訊整合測試，檔案：tests/integration/test_us2_realtime.py（FR-012、FR-022；AC-030）
  - `test_ac_030_student_receives_activity_ended`：學生 WebSocket 已連線，老師確認後建立新活動，學生
    收到 `activity.state_changed`（`status=ENDED`、`version` 已遞增）。
  - `test_heartbeat_updates_last_seen`：使用 FakeClock。
  - `test_joined_student_gets_initial_state_snapshot`
- [X] T056 [P] [US2] 撰寫 US2 契約測試，檔案：tests/contract/test_us2_contract.py（FR-006、FR-019；SC-006；contracts/http-api.md）
  - 驗證下列端點的回應欄位與錯誤碼／HTTP 狀態：`POST /api/sessions/student`、`GET /api/sessions/me`、
    `GET /api/activities/{join_code}/groups`、`POST /api/join`、`POST /api/leave`。
  - 錯誤碼與狀態需符合 contracts 的「加入檢查順序」表，`message` 皆為繁體中文。
- [X] T057 [US2] 在 Node 測試中加入等待畫面反應的案例，檔案：tests/frontend/view_state.test.mjs（FR-022；AC-030）
  - `waitingViewReaction(payload, current)`：
    - **正常案例**：所屬活動 `status=ENDED` 且 `version` 較新時回傳 `"show_ended_and_return"`。
    - **邊界案例**：其他 `activity_id` 的事件回傳 `"ignore"`；同活動但 `version` 不較新時回傳
      `"ignore"`；所屬活動 `status=PREPARING` 回傳 `"ignore"`。
  - 檔案與 T042 相同，需在 T042 之後撰寫。

### Implementation for User Story 2

- [X] T058 [US2] 實作 `AuthService.enter_as_student()`（依賴 T043），檔案：src/quiz_app/services/auth_service.py（FR-001、FR-019）
  - 以 `SessionStore.create(Role.STUDENT)` 建立 Session。
- [X] T059 [US2] 實作 `MembershipService` 的加入流程（依賴 T019、T020、T022、T023），檔案：src/quiz_app/services/membership_service.py（FR-006 ~ FR-009、FR-015 ~ FR-017、FR-021；AC-001、AC-002、AC-009、AC-010、AC-015 ~ AC-017、AC-019、AC-020、AC-028）
  - 常數 `PRESENCE_TIMEOUT_SECONDS = 30`。
  - `get_joinable_activity(join_code)`：依序檢查格式、存在、未結束。
  - `get_participant(session)`。
  - `join_group(session, join_code, group_name, nickname)`：
    - 依 contracts 的 7 步驟順序檢查；暱稱「去除前後空白後 1～20 字」且不檢查重複。
    - 已有紀錄時更新組別、暱稱、`joined_at`、`last_seen`，並清除 `left_at`（FR-009）。
    - 活動 `is_group_locked()` 且要換到不同組別時丟出 `GROUP_LOCKED`。
  - `leave(session)`：設定 `left_at`，可重複呼叫。
  - `heartbeat(session)`：更新 `last_seen`，回傳所屬活動狀態；未加入時回傳 None。
  - 時間一律取自 `Clock`；方法為同步且不含 `await`（research R-05）。
- [X] T060 [US2] 實作學生身分 API（依賴 T058、T059），檔案：src/quiz_app/api/auth_controller.py（FR-001、FR-019）
  - `POST /api/sessions/student` 回傳 201。
  - `GET /api/sessions/me`：回傳 role 與 participant（含 `online`）；token 無效時回 401。
- [X] T061 [US2] 實作學生加入 API（依賴 T031、T059），檔案：src/quiz_app/api/join_controller.py（FR-006 ~ FR-008、FR-021；AC-002、AC-009、AC-010、AC-016）
  - `GET /api/activities/{join_code}/groups`、`POST /api/join`（200）、`POST /api/leave`（204）。
  - 三者都使用 `student_session` dependency。
- [X] T062 [US2] 在 `create_app` 中完成 US2 的組裝（依賴 T028、T060、T061），檔案：src/quiz_app/main.py（FR-012、FR-022）
  - `include_router` JoinController。
  - 在 `MessageRouter` 註冊 `"heartbeat"`，呼叫 `MembershipService.heartbeat`（老師送的忽略）。
  - 以 `RealtimeGateway.add_snapshot_provider` 加入學生快照：已加入的學生在連線時收到所屬活動的
    `activity.state_changed`。
- [X] T063 [US2] 在 `view_state.js` 加入 `waitingViewReaction`，讓 T057 通過（依賴 T048），檔案：src/quiz_app/static/js/view_state.js（FR-022；AC-030）
  - 純函式；比較 `activity_id` 與 `version`，規則依 contracts/websocket.md。
- [X] T064 [US2] 在角色進入畫面加入「學生」按鈕，檔案：src/quiz_app/static/js/role_entry_view.js（FR-001、FR-019）
  - 點選後 `POST /api/sessions/student`，成功時 `setToken` 並導向 `/student`。
- [X] T065 [US2] 實作學生加入畫面，檔案：src/quiz_app/static/student.html、src/quiz_app/static/js/student_join_view.js（FR-006 ~ FR-008、FR-016、FR-019；AC-001、AC-002、AC-009、AC-010、AC-017）
  - 載入時先 `TabIdentity.init()`，再 `GET /api/sessions/me`：
    - 401：回到 `/`。
    - 已加入且 `online`：直接切換到等待畫面。
  - 輸入活動代碼後 `GET /api/activities/{code}/groups`，以下拉選單顯示組別，並提供「自行輸入組別名稱」
    的文字框。
  - 送出 `POST /api/join`；錯誤一律以 `showError` 顯示，不得無訊息失敗。
- [X] T066 [US2] 實作組別等待畫面（依賴 T063），檔案：src/quiz_app/static/js/group_waiting_view.js（FR-009、FR-012、FR-021、FR-022；AC-014、AC-030）
  - 顯示活動代碼、組別名稱、暱稱。
  - 以 `createRealtimeClient({heartbeat: true})` 連線。
  - 收到 `activity.state_changed` 時呼叫 `waitingViewReaction()`；結果為 `"show_ended_and_return"`
    時顯示「活動已結束」並回到加入畫面。
  - 「離開活動」按鈕：`POST /api/leave` 後關閉連線並回到加入畫面。

**Checkpoint**: 執行 Phase 關卡指令並回報結果；手動執行 quickstart 情境 3 ~ 6、9、11 ~ 13。

---

## Phase 5: User Story 3 — 老師查看已加入的組別與人數（Priority: P3）

**Goal**: 老師看到所有組別（含 0 人組）的在線人數與暱稱；學生加入、換組或離開時立即推播，關閉分頁
則在 35 秒內反映。

**Independent Test**: `tests/integration/test_us3_roster.py` 與 `tests/integration/test_sc_003_scale.py`
全部通過；老師畫面的人數會自動更新。

### Tests for User Story 3

- [X] T067 [P] [US3] 撰寫在線判定與推播的單元測試（FakeClock、假 publisher），檔案：tests/unit/test_membership_presence.py（FR-011、FR-012；AC-014、AC-026）
  - `list_online_members` 排除已按離開與超過 30 秒未連繫的學生（30.0 秒仍在線，30.001 秒離線）。
  - `expire_stale()`：回傳人數有變動的 activity_id 集合，且每個活動只發布一次 `roster.updated`；
    沒有變化時不發布。
  - `join_group`、`leave` 都以 `Audience(activity_id, role=TEACHER)` 發布 `roster.updated`。
- [X] T068 [P] [US3] 撰寫 `get_roster` 的單元測試，檔案：tests/unit/test_activity_service_roster.py（FR-010、FR-011；AC-013、AC-018、AC-028）
  - 包含 0 人組，且依建立順序排列。
  - 暱稱依 `joined_at` 排序，相同暱稱都列出。
  - 不存在的 activity_id 丟出 `ACTIVITY_NOT_FOUND`。
- [X] T069 [P] [US3] 撰寫 US3 整合測試，檔案：tests/integration/test_us3_roster.py（FR-010 ~ FR-012、FR-014；AC-003、AC-011 ~ AC-014、AC-018、AC-022、AC-026；SC-004、SC-005）
  - `test_ac_003_two_groups_counts`
  - `test_ac_012_three_students_same_group`
  - `test_ac_013_empty_group_listed_with_zero`
  - `test_ac_018_nicknames_listed`
  - `test_ac_022_three_tabs_same_group_count_three`：3 個學生 token。
  - `test_ac_014_leave_pushes_roster_update`：老師 WebSocket 收到人數為 1 的 `roster.updated`。
  - `test_ac_026_closed_tab_expires_after_timeout`：FakeClock 前進 31 秒並呼叫 `sweep_once()` 後，
    收到人數為 1 的推播。
  - `test_teacher_gets_initial_roster_snapshot`
  - `test_ac_011_student_cannot_read_roster`：學生 token 回 403，且 body 不含 `groups`（AC-011、FR-014）。
  - `test_roster_requires_token`：沒有 token 回 401（憲章原則 IV）。
- [X] T070 [P] [US3] 撰寫 SC-003 規模測試，檔案：tests/integration/test_sc_003_scale.py（FR-011；SC-003）
  - 建立 40 個學生 token，分散加入 6 組，roster 各組人數與實際完全相符。
  - 其中 10 人離開後，人數仍完全相符。
- [X] T071 [P] [US3] 撰寫 US3 契約測試，檔案：tests/contract/test_us3_contract.py（FR-010；SC-006；contracts/http-api.md、contracts/websocket.md）
  - `GET /api/teacher/activities/{id}/roster` 的欄位符合 contracts；不存在時回 404。
  - `roster.updated` 的 payload 與 GET roster 的回應完全相同。

### Implementation for User Story 3

- [X] T072 [US3] 在 `MembershipService` 加入在線判定與推播（依賴 T059、T025），檔案：src/quiz_app/services/membership_service.py（FR-011、FR-012；AC-014、AC-026）
  - `list_online_members(activity_id) -> dict[group_id, list[Participant]]`：依
    `is_online(clock.monotonic(), 30)` 篩選。
  - `expire_stale() -> set[str]`：比對上次記錄的在線集合，找出變動的活動並各發布一次 `roster.updated`。
  - `join_group` 與 `leave` 成功後發布 `roster.updated`。
  - payload 由 `GroupRosterEntry.from_activity()` 產生，送給 `Audience(activity_id, role=TEACHER)`。
- [X] T073 [US3] 實作 `ActivityService.get_roster(session, activity_id)`（依賴 T044、T072），檔案：src/quiz_app/services/activity_service.py（FR-010、FR-011；AC-003、AC-013）
  - 以 `GroupRosterEntry.from_activity(activity, list_online_members())` 產生列表。
  - 活動不存在時丟出 `ACTIVITY_NOT_FOUND`。
- [X] T074 [US3] 實作 `PresenceSweeper`（依賴 T072），檔案：src/quiz_app/realtime/presence_sweeper.py（FR-012；AC-026）
  - `INTERVAL_SECONDS = 1`。
  - `sweep_once()` 呼叫 `MembershipService.expire_stale()`。
  - `run()` 以 `asyncio.sleep(INTERVAL_SECONDS)` 迴圈執行；例外只記錄 log、不中止迴圈；可被取消。
- [X] T075 [US3] 實作 `GET /api/teacher/activities/{activity_id}/roster`（依賴 T073），檔案：src/quiz_app/api/activity_controller.py（FR-010、FR-014；AC-003）
  - 使用 `teacher_session` dependency。
- [X] T076 [US3] 在 `create_app` 中完成 US3 的組裝（依賴 T074、T075），檔案：src/quiz_app/main.py（FR-010、FR-012）
  - lifespan 啟動 `PresenceSweeper.run()` 的 task，關閉時取消。
  - 以 `RealtimeGateway.add_snapshot_provider` 加入老師快照：目前活動存在時，送出
    `activity.state_changed` 與 `roster.updated`。
- [X] T077 [US3] 在老師畫面加入組別列表，檔案：src/quiz_app/static/js/teacher_console_view.js（FR-010 ~ FR-012；AC-003、AC-012 ~ AC-014、AC-018、AC-022、AC-026）
  - 顯示組別名稱、在線人數、暱稱，0 人組也顯示。
  - 初次載入時 `GET roster`。
  - 以 `createRealtimeClient({heartbeat: false})` 連線：
    - 只套用 `activity_id` 等於目前顯示活動的事件，其他活動的事件（例如舊活動 `ENDED`）直接忽略
      （contracts/websocket.md）。
    - 收到 `roster.updated` 時整份取代列表；收到 `activity.state_changed` 時更新狀態顯示。

**Checkpoint**: 執行 Phase 關卡指令並回報結果；手動執行 quickstart 情境 3、7、8、14。

---

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: 圖表一致性、程式碼品質、機敏資料檢查、文件與最終驗證

- [X] T078 [P] 實作圖表一致性檢查腳本（雙向），檔案：scripts/verify_diagrams.py（憲章原則 VIII；research R-10）
  - **類別圖 → 程式**：從 `diagrams/001-class.puml` 解析 class／enum／interface 名稱與方法名稱，以 `ast`
    確認 `src/quiz_app/` 中都有同名的類別與方法。
  - **程式 → 類別圖**：`domain`、`services`、`repositories`、`realtime`、`infra` 套件中每個公開類別
    （class、Enum、Protocol，名稱不以 `_` 開頭）及其公開方法，都必須出現在類別圖。
  - **名稱對應規則**（R-10）：
    - 類別圖中的私有成員 `- name` 對應程式的 `_name`；公開成員 `+ name` 對應同名、不以 `_` 開頭的成員。
    - Enum 的成員名稱雙向比對。
    - `__dunder__` 方法（含 dataclass 自動產生的方法）不比對；程式中的私有成員（`_name`）只在類別圖
      列出時才比對。
  - **排除**：`main.py`、`__main__.py`、`api/schemas.py`、`api/deps.py`，以及型別別名
    `MessageHandler`、`SnapshotProvider`（R-10）。
  - **組件圖**：從 `diagrams/001-component.puml` 解析組件名稱，依 plan.md「圖表與程式對應」表比對
    檔案是否存在。
  - 結果：全部一致時印出「圖表與程式一致」並以 0 結束；否則逐項列出差異（標明方向）並以 1 結束。
- [X] T079 [P] 撰寫 `verify_diagrams.py` 的單元測試，檔案：tests/unit/test_verify_diagrams.py（憲章原則 VIII）
  - **正常案例**：目前的程式與圖表一致，回傳 0。
  - **邊界案例**：
    - 以暫存的 `.puml` 加入一個不存在的類別與方法時回傳 1，並列出兩者名稱（圖表 → 程式）。
    - 以暫存的程式目錄加入一個圖表中沒有的公開類別時回傳 1（程式 → 圖表）。
    - 排除清單中的檔案（例如 `main.py` 的 `AppContainer`）不會被回報。
    - 類別圖的 `- generate_unique_join_code` 對應程式的 `_generate_unique_join_code`，不會被回報。
    - 程式中未列在圖上的私有方法與 `__init__` 不會被回報；Enum 少一個成員時回傳 1。
- [X] T080 [P] 撰寫「log 不含機敏資料」測試，檔案：tests/integration/test_no_secrets_in_logs.py（憲章原則 II；FR-002）
  - 以 `caplog` 擷取老師登入（含錯誤通行碼）、學生加入與 WebSocket auth 的 log。
  - 斷言 log 中不出現通行碼與任何 token 字串。
- [X] T081 建立 README，檔案：README.md（憲章原則 VII；plan.md Constraints）
  - 以繁體中文說明專案簡介、先決條件（Python 3.11+、Node.js 22.12+、Java、`plantuml.jar` 的版本與取得
    方式）、安裝、啟動、測試（單一指令 `python -m pytest`，已包含前端測試）與圖表指令
    （`java -jar plantuml.jar -charset UTF-8 "./diagrams/*.puml"`）。
  - 連到 `specs/001-user-roles-groups/quickstart.md`。
  - 註明只監聽 127.0.0.1、必須以單一 worker 執行。
- [X] T082 執行 `ruff check src tests` 與 `mypy`（strict），修正全部問題，使所有函式具型別標註。檔案：src/quiz_app/**/*.py（憲章原則 VII）
- [X] T083 重新產生圖表並驗證一致性，檔案：diagrams/*.puml、diagrams/*.png（憲章原則 VIII）
  - 執行 `java -jar plantuml.jar -charset UTF-8 "./diagrams/*.puml"` 與 `python scripts/verify_diagrams.py`。
  - 確認所有 PNG 寬高不超過 4096 px（憲章 1.0.1）。
  - 有差異時修正程式，或更新 `.puml` 並重新產生 PNG，直到一致。
  - 時序圖的呼叫順序，以 Phase 3 ~ 5 的整合測試全部通過作為佐證。
- [X] T084 依 quickstart.md 的手動驗證情境 1 ~ 14 逐項操作，結果記錄於 specs/001-user-roles-groups/checklists/quickstart-validation.md（SC-001 ~ SC-006；AC-001、AC-002、AC-004、AC-005、AC-008、AC-009、AC-013、AC-014、AC-016、AC-022、AC-023、AC-026 ~ AC-030）
  - 每項記錄「通過／失敗」與觀察。
- [X] T085 最終測試回報，檔案：specs/001-user-roles-groups/checklists/test-report.md（憲章原則 III）
  - 執行 `python -m pytest`（已包含前端測試）。
  - 記錄實際指令、通過與失敗數量，以及 AC 覆蓋清單（每條 AC 對應的測試函式）。

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup（Phase 1）**：無相依，可立即開始。
- **Foundational（Phase 2）**：依賴 Setup，**阻擋所有 user story**。T005 夾具最先建立。
- **US1（Phase 3）**：依賴 Foundational。
- **US2（Phase 4）**：依賴 Foundational。測試以 `seed_activity` 建立活動，可不依賴 US1 獨立驗證；
  但 T058 擴充 T043 的檔案，T055（AC-030）需要 US1 的建立活動 API，因此實務上排在 US1 之後。
- **US3（Phase 5）**：依賴 US2 的 `MembershipService.join_group`（T059）；T077 修改 US1 的
  `teacher_console_view.js`。
- **Polish（Phase 6）**：依賴所有 user story 完成。
- **每個 Phase 結束都要通過 Phase 關卡**（憲章原則 III），否則不得進入下一個 Phase。

### User Story Dependencies

```text
Setup ─▶ Foundational ─▶ US1 (P1, MVP) ─▶ US2 (P2) ─▶ US3 (P3) ─▶ Polish
```

### Within Each Phase

- 測試先寫並確認失敗，再實作。
- 順序：models → services → controllers → `main.py` 組裝 → 前端畫面。
- 同一檔案的任務依編號循序進行：
  - `auth_service.py`：T043 → T058
  - `activity_service.py`：T044 → T073
  - `membership_service.py`：T059 → T072
  - `main.py`：T032 → T047 → T062 → T076
  - `auth_controller.py`：T045 → T060
  - `activity_controller.py`：T046 → T075
  - `view_state.js`：T048 → T063
  - `role_entry_view.js`：T049 → T064
  - `teacher_console_view.js`：T050 → T077
  - `tests/unit/test_auth_service.py`：T038 → T052
  - `tests/frontend/view_state.test.mjs`：T042 → T057

### Parallel Opportunities

- **Setup**：T002、T003。
- **Foundational 測試**：T005 完成後，T006 ~ T014 全部可平行。
- **Foundational 實作**：
  - 可平行的第一批：T015、T016、T017、T018、T021、T022、T023、T034、T035、T036、T037。
  - T017 完成後：T019、T025、T030。
  - T018 完成後：T020、T024、T029。
- **US1**：測試 T038 ~ T042 可平行；T048、T049 可與 T043 ~ T046 平行。
- **US2**：測試 T051、T053 ~ T056 可平行（T052 與 T038 同檔、T057 與 T042 同檔，需循序）。
- **US3**：測試 T067 ~ T071 可平行。
- **Polish**：T078 ~ T080 可平行。

---

## Parallel Example: Foundational

```text
# T005 夾具完成後，測試一起寫：
Task: "T006 撰寫 InputValidator 單元測試，檔案：tests/unit/test_input_validator.py"
Task: "T013 撰寫 tab_identity.js 的 Node 測試，檔案：tests/frontend/tab_identity.test.mjs"
Task: "T014 撰寫 realtime_client.js 的 Node 測試，檔案：tests/frontend/realtime_client.test.mjs"

# 實作第一批（互不相依的檔案）：
Task: "T015 實作 Clock 與 SystemClock，檔案：src/quiz_app/infra/clock.py"
Task: "T016 實作 Settings，檔案：src/quiz_app/infra/settings.py"
Task: "T017 實作列舉，檔案：src/quiz_app/domain/enums.py"
Task: "T018 實作錯誤類別，檔案：src/quiz_app/domain/errors.py"
Task: "T035 實作 tab_identity.js"
Task: "T036 實作 realtime_client.js"
```

## Parallel Example: User Story 1

```text
# 測試一起寫：
Task: "T038 撰寫 AuthService 老師進入的單元測試，檔案：tests/unit/test_auth_service.py"
Task: "T039 撰寫 ActivityService 建立活動的單元測試，檔案：tests/unit/test_activity_service.py"
Task: "T040 撰寫 US1 整合測試，檔案：tests/integration/test_us1_teacher_activity.py"
Task: "T041 撰寫 US1 契約測試，檔案：tests/contract/test_us1_contract.py"
Task: "T042 撰寫老師畫面狀態判斷的 Node 測試，檔案：tests/frontend/view_state.test.mjs"

# 後端與前端可同時進行：
Task: "T044 實作 ActivityService，檔案：src/quiz_app/services/activity_service.py"
Task: "T048 實作 view_state.js 的 teacherPageState"
Task: "T049 實作角色進入畫面，檔案：src/quiz_app/static/index.html、role_entry_view.js"
```

## Parallel Example: User Story 2

```text
Task: "T051 撰寫 MembershipService 加入流程的單元測試，檔案：tests/unit/test_membership_service.py"
Task: "T053 撰寫 US2 加入流程整合測試，檔案：tests/integration/test_us2_student_join.py"
Task: "T054 撰寫存取控制整合測試，檔案：tests/integration/test_us2_access_control.py"
Task: "T055 撰寫 US2 即時通訊整合測試，檔案：tests/integration/test_us2_realtime.py"
Task: "T056 撰寫 US2 契約測試，檔案：tests/contract/test_us2_contract.py"
```

## Parallel Example: User Story 3

```text
Task: "T067 撰寫在線判定與推播的單元測試，檔案：tests/unit/test_membership_presence.py"
Task: "T068 撰寫 get_roster 的單元測試，檔案：tests/unit/test_activity_service_roster.py"
Task: "T069 撰寫 US3 整合測試，檔案：tests/integration/test_us3_roster.py"
Task: "T070 撰寫 SC-003 規模測試，檔案：tests/integration/test_sc_003_scale.py"
Task: "T071 撰寫 US3 契約測試，檔案：tests/contract/test_us3_contract.py"
```

---

## Implementation Strategy

### MVP First（只做 User Story 1）

1. 完成 Phase 1 Setup。
2. 完成 Phase 2 Foundational，並通過 Phase 關卡。
3. 完成 Phase 3 US1：老師可進入、建立活動並取得代碼。
4. **停下來驗證**：通過 Phase 關卡，並手動執行 quickstart 情境 1、2。

### Incremental Delivery

1. Setup＋Foundational：骨架、身分、錯誤格式、WebSocket 端點完成。
2. US1：老師建立活動（MVP，可展示）。
3. US2：學生加入與即時結束通知（可展示完整「老師開活動、學生加入」流程）。
4. US3：即時人數（完成本子功能所有驗收準則）。
5. Polish：圖表雙向一致性、品質檢查、最終回報。

每一步都必須通過 Phase 關卡，且不得破壞前一步的測試。

---

## Notes

- [P]：不同檔案且不依賴尚未完成的任務。
- 每個任務都標註 FR／AC／SC，以便追溯（憲章原則 VI）。
- 不得在程式、測試、文件或 log 中寫入真實通行碼；測試一律使用 `"test-pass"`（憲章原則 II）。
- 每完成一個任務或一組相關任務就 commit；commit 前確認 `.env` 未被加入。
- 若實作時發現圖表需要調整，必須同步更新 `.puml`，並以
  `java -jar plantuml.jar -charset UTF-8 "./diagrams/*.puml"` 重新產生 PNG（憲章原則 VIII，1.0.1）。

---

## Phase 7: Convergence

- [X] T086 讓已結束活動的學生不再計入任何組別：`MembershipService.list_online_members` 對狀態為 ENDED 的活動回傳空結果，`/api/sessions/me` 對已結束活動的參與者回傳 `online: false`，並補上單元與整合測試（結束活動後 GET 該活動 roster 各組 0 人），檔案：src/quiz_app/services/membership_service.py、src/quiz_app/api/auth_controller.py、tests/unit/test_membership_presence.py、tests/integration/test_us3_roster.py per FR-022 (partial)
- [X] T087 補上「進行中時離開後重新加入只能回原組別」的自動化測試：離開後改選其他組別回傳 409 `GROUP_LOCKED`，改回原組別成功，檔案：tests/integration/test_us2_student_join.py per FR-017、Constitution III (partial)
- [X] T088 修正 `ActivityService.create_activity` 的 docstring，使處理順序與實作及 T044 一致（先產生活動代碼，再結束舊活動並推播），檔案：src/quiz_app/services/activity_service.py per plan: T044 處理順序、Constitution VII (contradicts)