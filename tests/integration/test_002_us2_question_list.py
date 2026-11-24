"""US-02 整合測試：老師查看匯入後的題目清單（FR-001、FR-003、FR-018、FR-019）。

每條 AC 一個 `test_002_ac_###_…`；以假的 GuidedNotesGateway 提供學習單，不連線 Google。
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from support.guided_notes_builder import build_guided_notes, group, single

Header = Callable[[str], dict[str, str]]
GROUPS = ["第一組", "第二組"]
LIST_PATH = "/api/teacher/questions"


def _get(client: TestClient, header: dict[str, str]) -> Any:
    return client.get(LIST_PATH, headers=header)


@pytest.fixture
def activity(seed_activity: Callable[..., Any]) -> Any:
    return seed_activity(GROUPS)


def test_002_ac_019_list_survives_reload(
    activity: Any,
    teacher_token: str,
    import_questions: Any,
    fake_gateway: Any,
    client: TestClient,
    auth_header: Header,
) -> None:
    fake_gateway.use_grid(build_guided_notes([single(n) for n in range(1, 5)]).grid)
    imported = import_questions(teacher_token).json()
    first = _get(client, auth_header(teacher_token))
    second = _get(client, auth_header(teacher_token))
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json() == imported
    assert imported["question_set"]["total"] == 4


def test_002_ac_018_not_imported_is_null(
    activity: Any, teacher_token: str, client: TestClient, auth_header: Header
) -> None:
    response = _get(client, auth_header(teacher_token))
    assert response.status_code == 200
    assert response.json() == {"question_set": None}


def test_no_activity_is_null(teacher_token: str, client: TestClient, auth_header: Header) -> None:
    assert _get(client, auth_header(teacher_token)).json() == {"question_set": None}


def test_002_ac_018_new_activity_shows_null(
    activity: Any,
    teacher_token: str,
    import_questions: Any,
    client: TestClient,
    auth_header: Header,
) -> None:
    import_questions(teacher_token)
    created = client.post(
        "/api/teacher/activities",
        json={"group_names": ["甲", "乙"], "confirm_end_current": True},
        headers=auth_header(teacher_token),
    )
    assert created.status_code == 201
    assert _get(client, auth_header(teacher_token)).json() == {"question_set": None}


def test_in_progress_activity_still_lists(
    activity: Any,
    teacher_token: str,
    import_questions: Any,
    client: TestClient,
    auth_header: Header,
) -> None:
    from quiz_app.domain.enums import ActivityStatus

    import_questions(teacher_token)
    activity.status = ActivityStatus.IN_PROGRESS
    body = _get(client, auth_header(teacher_token)).json()
    assert body["question_set"]["total"] == 6


def test_002_ac_024_fallback_is_marked_in_list(
    activity: Any,
    teacher_token: str,
    import_questions: Any,
    fake_gateway: Any,
    client: TestClient,
    auth_header: Header,
) -> None:
    sheet = build_guided_notes([group(1, 2), group(2, 2, merge_label_with_right=[1]), single(3)])
    fake_gateway.use_grid(sheet.grid)
    import_questions(teacher_token)
    questions = _get(client, auth_header(teacher_token)).json()["question_set"]["questions"]
    assert [q["uses_fallback"] for q in questions] == [False, True, False]


def test_002_ac_028_missing_numbers_in_list(
    activity: Any,
    teacher_token: str,
    import_questions: Any,
    fake_gateway: Any,
    client: TestClient,
    auth_header: Header,
) -> None:
    fake_gateway.use_grid(build_guided_notes([single(n) for n in (1, 2, 4, 5)]).grid)
    import_questions(teacher_token)
    body = _get(client, auth_header(teacher_token)).json()["question_set"]
    assert body["missing_numbers"] == [3]


def test_list_has_no_positions_or_question_text(
    activity: Any,
    teacher_token: str,
    import_questions: Any,
    fake_gateway: Any,
    client: TestClient,
    auth_header: Header,
) -> None:
    sheet = build_guided_notes([group(1, 2), single(2)])
    fake_gateway.use_grid(sheet.grid)
    import_questions(teacher_token)
    text = _get(client, auth_header(teacher_token)).text
    for key in ('"row"', '"column"', '"cell"', '"blanks"', '"label"'):
        assert key not in text
    for question_text in sheet.question_texts:
        assert question_text not in text


# ---------- 存取控制（FR-001、FR-003） ----------


def test_002_ac_014_student_cannot_get_list(
    activity: Any,
    teacher_token: str,
    student_token: str,
    import_questions: Any,
    client: TestClient,
    auth_header: Header,
) -> None:
    import_questions(teacher_token)
    response = _get(client, auth_header(student_token))
    assert response.status_code == 403
    body = response.json()
    assert body["error"]["code"] == "FORBIDDEN"
    assert "question_set" not in body
    assert "學習單" not in response.text  # 工作表名稱


def test_002_ac_014_missing_token(activity: Any, client: TestClient) -> None:
    response = client.get(LIST_PATH)
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHENTICATED"


def test_student_receives_no_question_push(
    activity: Any,
    teacher_token: str,
    student_token: str,
    import_questions: Any,
    client: TestClient,
    auth_header: Header,
) -> None:
    """FR-003：老師匯入後，學生的 WebSocket 不會收到任何訊息，學生端回應也不含題目資訊。"""
    joined = client.post(
        "/api/join",
        json={"join_code": activity.join_code, "group_name": "第一組", "nickname": "小明"},
        headers=auth_header(student_token),
    )
    assert joined.status_code == 200
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "payload": {"token": student_token}})
        assert ws.receive_json()["type"] == "auth.ok"
        assert ws.receive_json()["type"] == "activity.state_changed"  # 連線時的初始快照

        assert import_questions(teacher_token).status_code == 200

        # 送出一則未知訊息：下一則收到的就是它的錯誤回覆，表示中間沒有任何推播。
        ws.send_json({"type": "probe", "payload": {}})
        reply = ws.receive_json()
        assert reply["payload"]["code"] == "UNKNOWN_MESSAGE"

    me = client.get("/api/sessions/me", headers=auth_header(student_token))
    assert me.status_code == 200
    text = json.dumps(me.json(), ensure_ascii=False)
    for word in ("question", "worksheet", "學習單"):
        assert word not in text
