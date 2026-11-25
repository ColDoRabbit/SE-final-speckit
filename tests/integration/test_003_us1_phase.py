"""US1 整合測試：老師開始與結束搶答（tasks T016）。

對應 FR-001 ~ FR-003；AC-001、AC-006、AC-008、AC-009、AC-011。
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient
from support.buzz_helpers import bearer, join_student, prepare_activity, start_buzz

END_PATH = "/api/teacher/buzz/end"


def _auth(ws: Any, token: str) -> None:
    ws.send_json({"type": "auth", "payload": {"token": token}})
    assert ws.receive_json()["type"] == "auth.ok"


def _assert_nothing_more(ws: Any) -> None:
    """送出未知訊息，下一則若就是它的錯誤回覆，代表中間沒有其他推播。"""
    ws.send_json({"type": "probe", "payload": {}})
    assert ws.receive_json()["payload"]["code"] == "UNKNOWN_MESSAGE"


def test_003_ac_001_students_switch_to_answer_sheet(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    student = join_student(client, container, activity, "第一組", "小明")
    with client.websocket_connect("/ws") as ws:
        _auth(ws, student)
        assert ws.receive_json()["payload"]["status"] == "PREPARING"  # 初始快照

        response = start_buzz(client, teacher_token)
        assert response.status_code == 200

        state = ws.receive_json()
        assert state["type"] == "activity.state_changed"
        assert state["payload"]["status"] == "IN_PROGRESS"
        assert state["payload"]["results_available"] is False
        progress = ws.receive_json()
        assert progress["type"] == "buzz.progress"
        assert [q["number"] for q in progress["payload"]["questions"]] == [1, 2, 3, 4, 5, 6]
        assert progress["payload"]["questions"][0]["blank_labels"] == [1, 2]
        _assert_nothing_more(ws)  # 學生收不到老師的 buzz.board


def test_003_teacher_receives_board_on_start(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    with client.websocket_connect("/ws") as ws:
        _auth(ws, teacher_token)
        assert ws.receive_json()["type"] == "activity.state_changed"
        assert ws.receive_json()["type"] == "roster.updated"

        assert start_buzz(client, teacher_token).status_code == 200

        assert ws.receive_json()["payload"]["status"] == "IN_PROGRESS"
        board = ws.receive_json()
        assert board["type"] == "buzz.board"
        assert board["payload"]["activity_id"] == activity.activity_id
        assert [g["name"] for g in board["payload"]["groups"]] == ["第一組", "第二組", "第三組"]
        _assert_nothing_more(ws)  # 老師收不到學生的 buzz.progress


def test_003_ac_006_end_switches_everyone_to_ended(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    student = join_student(client, container, activity, "第二組", "小華")
    assert start_buzz(client, teacher_token).status_code == 200
    with client.websocket_connect("/ws") as ws:
        _auth(ws, student)
        assert ws.receive_json()["payload"]["status"] == "IN_PROGRESS"
        assert ws.receive_json()["type"] == "buzz.progress"  # 連線快照（AC-022）

        response = client.post(END_PATH, headers=bearer(teacher_token))
        assert response.status_code == 200
        assert response.json()["activity"]["status"] == "ENDED"

        state = ws.receive_json()
        assert state["type"] == "activity.state_changed"
        assert state["payload"]["status"] == "ENDED"
        assert state["payload"]["results_available"] is True
        assert state["payload"]["version"] == activity.version


def test_003_ac_008_cannot_start_without_questions(
    client: TestClient, teacher_token: str, seed_activity: Callable[..., Any]
) -> None:
    activity = seed_activity(["第一組", "第二組"])
    response = start_buzz(client, teacher_token)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "QUESTIONS_NOT_IMPORTED"
    assert response.json()["error"]["message"] == "請先匯入題目，再開始搶答。"
    assert activity.status.value == "PREPARING"
    assert activity.version == 1


def test_003_ac_009_cannot_start_twice_or_end_while_preparing(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)

    not_started = client.post(END_PATH, headers=bearer(teacher_token))
    assert not_started.status_code == 409
    assert not_started.json()["error"]["code"] == "ACTIVITY_NOT_IN_PROGRESS"

    assert start_buzz(client, teacher_token).status_code == 200
    version = activity.version
    again = start_buzz(client, teacher_token)
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "BUZZ_ALREADY_STARTED"
    assert [d["message"] for d in again.json()["error"]["details"]] == ["目前階段：進行中"]
    assert activity.version == version

    assert client.post(END_PATH, headers=bearer(teacher_token)).status_code == 200
    after_end = start_buzz(client, teacher_token)
    assert after_end.status_code == 409
    assert after_end.json()["error"]["code"] == "BUZZ_ALREADY_STARTED"
    assert [d["message"] for d in after_end.json()["error"]["details"]] == ["目前階段：已結束"]
    assert activity.status.value == "ENDED"

    ended_again = client.post(END_PATH, headers=bearer(teacher_token))
    assert ended_again.status_code == 409
    assert ended_again.json()["error"]["code"] == "ACTIVITY_NOT_IN_PROGRESS"


def test_003_no_activity_at_all(client: TestClient, teacher_token: str) -> None:
    for response in (
        start_buzz(client, teacher_token),
        client.post(END_PATH, headers=bearer(teacher_token)),
    ):
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "NO_CURRENT_ACTIVITY"


def test_003_ac_011_students_cannot_start_or_end(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    student = join_student(client, container, activity, "第一組", "小明")

    for path in ("/api/teacher/buzz/start", END_PATH):
        forbidden = client.post(path, headers=bearer(student))
        assert forbidden.status_code == 403
        assert forbidden.json()["error"]["code"] == "FORBIDDEN"
        missing = client.post(path)
        assert missing.status_code == 401
        assert missing.json()["error"]["code"] == "UNAUTHENTICATED"
    assert activity.status.value == "PREPARING"
    assert activity.version == 1

    assert start_buzz(client, teacher_token).status_code == 200
    forbidden_end = client.post(END_PATH, headers=bearer(student))
    assert forbidden_end.status_code == 403
    assert activity.status.value == "IN_PROGRESS"
