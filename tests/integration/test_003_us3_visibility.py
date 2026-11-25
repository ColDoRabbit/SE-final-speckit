"""可見性整合測試：搶答結束前學生看不到任何答案（tasks T033）。

對應 FR-012 ~ FR-015；AC-005、AC-018、AC-019；SC-003；research R-25。

各組以含唯一標記字串的答案送出，再以 `find_answer_leaks` 掃描學生收到的所有推播與回應：
不得出現答案欄位（`answers`、`answer`、`text`），也不得出現任何標記字串（包括本組自己的答案）。
對照組以 `BuzzBoard.to_result_payload()` 證明同一份資料確實含有標記，掃描方法有效。
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient
from support.buzz_helpers import (
    bearer,
    find_answer_leaks,
    join_student,
    prepare_activity,
    start_buzz,
    submit,
)

OWN_MARKER = "ANSWER-MARKER-第一組"
OTHER_MARKERS = ("ANSWER-MARKER-第二組-1", "ANSWER-MARKER-第二組-2")
LONG_MARKER = "ANSWER-MARKER-太長"
MARKERS = (OWN_MARKER, *OTHER_MARKERS, LONG_MARKER)
BOARD_PATH = "/api/teacher/buzz/board"


def _drain(ws: Any) -> list[dict[str, Any]]:
    """取出目前已送達的所有訊息：送出未知訊息，讀到它的錯誤回覆為止。"""
    ws.send_json({"type": "probe", "payload": {}})
    messages: list[dict[str, Any]] = []
    while True:
        message = ws.receive_json()
        if message["type"] == "error" and message["payload"].get("code") == "UNKNOWN_MESSAGE":
            return messages
        messages.append(message)


class _Quiz:
    """第一組（學生 A）與第二組（學生 B）各搶到一題，且都含標記字串。"""

    def __init__(self, client: TestClient, container: Any, clock: Any, teacher: str) -> None:
        self.activity = prepare_activity(container, clock)
        self.student_a = join_student(client, container, self.activity, "第一組", "小明")
        self.student_b = join_student(client, container, self.activity, "第二組", "小華")
        assert start_buzz(client, teacher).status_code == 200
        self.board = container.buzz_repository.find_by_activity(self.activity.activity_id)


def test_003_ac_018_student_receives_no_answers(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    quiz = _Quiz(client, container, clock, teacher_token)
    responses: list[Any] = []
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "payload": {"token": quiz.student_a}})
        assert ws.receive_json()["type"] == "auth.ok"

        own = submit(client, quiz.student_a, 3, [OWN_MARKER])
        assert own.status_code == 200
        other = submit(client, quiz.student_b, 1, list(OTHER_MARKERS))
        assert other.status_code == 200
        taken = submit(client, quiz.student_a, 1, ["第一組也想要", "第一題"])
        assert taken.json()["error"]["code"] == "QUESTION_ALREADY_TAKEN"
        again = submit(client, quiz.student_a, 3, [OWN_MARKER + "-修改"])
        assert again.json()["error"]["code"] == "ALREADY_SUBMITTED"
        too_long = submit(client, quiz.student_a, 4, [LONG_MARKER + "字" * 200])
        assert too_long.json()["error"]["code"] == "INVALID_ANSWER"
        responses += [own, taken, again, too_long]

        messages = _drain(ws)

    progress = [m for m in messages if m["type"] == "buzz.progress"]
    assert len(progress) == 2  # 兩次搶答成功各一次
    assert progress[-1]["payload"]["questions"][0]["winner_group_name"] == "第二組"
    assert all(m["type"] != "buzz.board" for m in messages)  # 學生收不到老師的總覽
    assert find_answer_leaks(messages, MARKERS) == []

    for path in ("/api/buzz/sheet", "/api/sessions/me"):
        response = client.get(path, headers=bearer(quiz.student_a))
        assert response.status_code == 200
        responses.append(response)
    for response in responses:
        assert find_answer_leaks(response.json(), MARKERS) == [], response.request.url


def test_003_control_group_proves_the_scan_works(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    """同一份作答總覽的結果內容含標記字串與答案欄位，代表上面的「掃描為空」有意義。"""
    quiz = _Quiz(client, container, clock, teacher_token)
    assert submit(client, quiz.student_a, 3, [OWN_MARKER]).status_code == 200
    assert submit(client, quiz.student_b, 1, list(OTHER_MARKERS)).status_code == 200

    leaks = find_answer_leaks(quiz.board.to_result_payload(), MARKERS)
    assert "$.questions[0].answers" in leaks
    assert "$.questions[0].answers[0].text" in leaks
    assert any(path.endswith("answers[0].text") and "[2]" in path for path in leaks)
    assert find_answer_leaks(quiz.board.to_board_payload(), MARKERS) != []


def test_003_teacher_push_contains_answers_but_students_do_not(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    """FR-014：老師的 buzz.board 含答案；同一次送出推播給學生的 buzz.progress 不含。"""
    quiz = _Quiz(client, container, clock, teacher_token)
    with (
        client.websocket_connect("/ws") as teacher_ws,
        client.websocket_connect("/ws") as student_ws,
    ):
        teacher_ws.send_json({"type": "auth", "payload": {"token": teacher_token}})
        student_ws.send_json({"type": "auth", "payload": {"token": quiz.student_a}})
        _drain(teacher_ws)
        _drain(student_ws)

        assert submit(client, quiz.student_b, 1, list(OTHER_MARKERS)).status_code == 200

        teacher_messages = _drain(teacher_ws)
        student_messages = _drain(student_ws)
    assert [m["type"] for m in teacher_messages] == ["buzz.board"]
    assert find_answer_leaks(teacher_messages, OTHER_MARKERS) != []
    assert [m["type"] for m in student_messages] == ["buzz.progress"]
    assert find_answer_leaks(student_messages, MARKERS) == []


def test_003_ac_005_students_cannot_choose_another_group(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    """AC-005：學生的 API 不接受組別參數；加上其他組的參數時結果與不加時完全相同。"""
    quiz = _Quiz(client, container, clock, teacher_token)
    assert submit(client, quiz.student_b, 1, list(OTHER_MARKERS)).status_code == 200
    second = quiz.activity.groups[1]

    plain = client.get("/api/buzz/sheet", headers=bearer(quiz.student_a))
    with_params = client.get(
        "/api/buzz/sheet",
        params={"group_id": second.group_id, "group_name": second.name},
        headers=bearer(quiz.student_a),
    )
    assert with_params.status_code == 200
    assert with_params.json() == plain.json()
    assert with_params.json()["own_group_name"] == "第一組"
    assert find_answer_leaks(with_params.json(), MARKERS) == []

    # 送出時夾帶其他組的組別也無效：作答一律記在請求者所屬的組別。
    disguised = client.post(
        "/api/buzz/answers",
        json={
            "question_number": 5,
            "answers": ["冒充第二組"],
            "group_id": second.group_id,
            "group_name": second.name,
        },
        headers=bearer(quiz.student_a),
    )
    assert disguised.status_code == 200
    assert quiz.board.winner_of(5).group_name == "第一組"


def test_003_ac_019_students_cannot_read_the_teacher_board(
    app: FastAPI, client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    """AC-019：學生要求老師的作答總覽被拒絕，回應不含任何答案。

    總覽端點在 Phase 6（T039）建立：建立後必須回 403 FORBIDDEN；建立前此路徑不存在（404）。
    兩種情況下回應都不得含答案；403 也由契約測試的 PROTECTED_ENDPOINTS 檢查（T036）。
    """
    quiz = _Quiz(client, container, clock, teacher_token)
    assert submit(client, quiz.student_b, 1, list(OTHER_MARKERS)).status_code == 200
    response = client.get(BOARD_PATH, headers=bearer(quiz.student_a))
    route_exists = any(getattr(route, "path", None) == BOARD_PATH for route in app.routes)
    assert response.status_code == (403 if route_exists else 404)
    if route_exists:
        assert response.json()["error"]["code"] == "FORBIDDEN"
    assert find_answer_leaks(response.json(), MARKERS) == []
