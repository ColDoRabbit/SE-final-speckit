"""子功能 003 搶答測試的共用輔助（憲章原則 III；tasks T004；research R-23、R-25）。

- `prepare_activity`：建立已匯入題目的「準備中」活動（不經 Google、不經匯入 API）。
- `join_student`、`start_buzz`、`submit`：以 HTTP 呼叫 001 與 003 的 API。
- `async_client`：併發測試使用的非同步用戶端（同一個事件迴圈，research R-23）。
- `find_answer_leaks`：遞迴掃描資料，找出答案欄位與標記字串（research R-25）。
- `find_status_leaks`：遞迴掃描資料，找出其他組作答狀況的欄位與其他組的組別名稱（research R-37）。
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Any

import httpx

from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.models import Activity, Group
from quiz_app.domain.questions import QuestionSet, SheetSource
from quiz_app.services.guided_notes_parser import GuidedNotesParser
from support.guided_notes_builder import QuestionSpec, build_guided_notes, group, single

DEFAULT_GROUPS = ("第一組", "第二組", "第三組")
# 會被視為「答案」的鍵名（學生端資料在搶答結束前不得出現，research R-25）。
ANSWER_KEYS = frozenset({"answers", "answer", "text"})
# 會透露其他組作答狀況的鍵名（學生端資料在搶答結束前不得出現，research R-37）。
STATUS_KEYS = frozenset({"taken", "winner_group_name", "winner", "submissions", "is_winner"})
_FAKE_SOURCE = SheetSource(
    url="https://docs.google.com/spreadsheets/d/1FakeSpreadsheetId0123456789abcdefghijklmnop/edit",
    spreadsheet_id="1FakeSpreadsheetId0123456789abcdefghijklmnop",
    spreadsheet_title="第三章學習單",
    worksheet_id=0,
    worksheet_title="學習單",
)


def default_questions() -> list[QuestionSpec]:
    """預設 6 題：第 1、2 題為各含 2 個子填空的題組，第 3 ~ 6 題為單題。"""
    return [group(1, 2), group(2, 2), *(single(number) for number in range(3, 7))]


def prepare_activity(
    container: Any,
    clock: Any,
    questions: Sequence[QuestionSpec] | None = None,
    groups: Sequence[str] = DEFAULT_GROUPS,
) -> Activity:
    """建立「準備中」活動並存入以 002 解析器產生的題目清單，回傳活動。

    題目清單由 002 的學習單產生器與 `GuidedNotesParser` 建立，與真實匯入的結果相同。
    """
    activity = Activity(
        activity_id=str(uuid.uuid4()),
        join_code=_unused_join_code(container),
        status=ActivityStatus.PREPARING,
        version=1,
        created_at=clock.now(),
        groups=[Group(group_id=str(uuid.uuid4()), name=name) for name in groups],
    )
    container.activity_repository.save_activity(activity)
    specs = list(questions) if questions is not None else default_questions()
    sheet = build_guided_notes(specs)
    container.question_repository.save(
        QuestionSet(
            activity_id=activity.activity_id,
            source=_FAKE_SOURCE,
            questions=GuidedNotesParser().parse(sheet.grid),
            imported_at=clock.now(),
            writable=True,
            service_account_email=None,
        )
    )
    return activity


def join_student(
    client: Any, container: Any, activity: Activity, group_name: str, nickname: str
) -> str:
    """建立學生 token 並以 001 的 `/api/join` 加入指定組別，回傳 token。"""
    token = str(container.session_store.create(Role.STUDENT).token)
    response = client.post(
        "/api/join",
        json={"join_code": activity.join_code, "group_name": group_name, "nickname": nickname},
        headers=bearer(token),
    )
    assert response.status_code == 200, response.text
    return token


def start_buzz(client: Any, teacher_token: str) -> Any:
    """老師開始搶答（POST /api/teacher/buzz/start），回傳回應。"""
    return client.post("/api/teacher/buzz/start", headers=bearer(teacher_token))


def submit(client: Any, token: str, number: int, answers: Sequence[str]) -> Any:
    """學生送出答案（POST /api/buzz/answers），回傳回應；`client` 可為同步或非同步用戶端。"""
    return client.post(
        "/api/buzz/answers",
        json={"question_number": number, "answers": list(answers)},
        headers=bearer(token),
    )


def async_client(app: Any) -> httpx.AsyncClient:
    """在測試的事件迴圈中直接呼叫 ASGI app，供 `asyncio.gather` 併發送出（research R-23）。"""
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def find_answer_leaks(data: Any, markers: Sequence[str] = ()) -> list[str]:
    """回傳所有答案鍵（`answers`、`answer`、`text`）與含有任一標記字串的值所在的路徑。

    路徑以 `$` 為根，例如 `$.questions[0].winner_group_name`；結果為空代表沒有洩漏。
    """
    leaks: list[str] = []
    _scan(data, "$", tuple(markers), leaks)
    return leaks


def find_status_leaks(data: Any, other_group_names: Sequence[str]) -> list[str]:
    """回傳透露其他組作答狀況的路徑（spec FR-012、FR-013；research R-37）。

    包含 `taken`、`winner_group_name`、`winner`、`submissions`、`is_winner` 鍵，以及等於或包含
    任一其他組組別名稱的值。路徑格式與 `find_answer_leaks` 相同；結果為空代表沒有洩漏。
    """
    leaks: list[str] = []
    _scan(data, "$", tuple(other_group_names), leaks, STATUS_KEYS)
    return leaks


def _scan(
    value: Any,
    path: str,
    markers: tuple[str, ...],
    leaks: list[str],
    keys: frozenset[str] = ANSWER_KEYS,
) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            child = f"{path}.{key}"
            if key in keys:
                leaks.append(child)
            _scan(key, f"{child}<key>", markers, leaks, keys)
            _scan(item, child, markers, leaks, keys)
    elif isinstance(value, list | tuple):
        for index, item in enumerate(value):
            _scan(item, f"{path}[{index}]", markers, leaks, keys)
    elif isinstance(value, str) and any(marker in value for marker in markers):
        leaks.append(path)


def _unused_join_code(container: Any) -> str:
    used = container.activity_repository.used_join_codes()
    for number in range(200000, 1000000):
        code = f"{number:06d}"
        if code not in used:
            return code
    raise AssertionError("沒有可用的活動代碼")
