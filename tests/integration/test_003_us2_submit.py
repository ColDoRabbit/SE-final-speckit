"""US2 整合測試：學生代表組別作答（tasks T025）。

對應 FR-005 ~ FR-013；AC-002、AC-004、AC-006、AC-013 ~ AC-017、AC-028、AC-029。
"""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient
from support.buzz_helpers import bearer, join_student, prepare_activity, start_buzz, submit

# 學習單產生器在「題目」欄填入的假題目敘述（「題目敘述第 N 題：請說明光合作用的反應物」，
# tests/support/guided_notes_builder.py）
QUESTION_TEXT_HINTS = ("題目敘述", "光合作用", "反應物")


def _setup(client: TestClient, container: Any, clock: Any, teacher_token: str) -> Any:
    activity = prepare_activity(container, clock)
    assert start_buzz(client, teacher_token).status_code == 200
    return activity


def _error(response: Any, status: int, code: str) -> dict[str, Any]:
    assert response.status_code == status, response.text
    error: dict[str, Any] = response.json()["error"]
    assert error["code"] == code
    return error


def _auth(ws: Any, token: str) -> None:
    """認證並讀掉搶答進行中的連線快照：activity.state_changed 與 buzz.progress（AC-022）。"""
    ws.send_json({"type": "auth", "payload": {"token": token}})
    assert ws.receive_json()["type"] == "auth.ok"
    assert ws.receive_json()["type"] == "activity.state_changed"
    assert ws.receive_json()["type"] == "buzz.progress"


def _winner(container: Any, activity: Any, number: int) -> Any:
    return container.buzz_repository.find_by_activity(activity.activity_id).winner_of(number)


def test_003_ac_002_first_group_wins(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = _setup(client, container, clock, teacher_token)
    first = join_student(client, container, activity, "第一組", "小明")
    second = join_student(client, container, activity, "第二組", "小華")

    won = submit(client, first, 1, ["葉綠體", "二氧化碳"])
    assert won.status_code == 200
    assert won.json()["status"] == "OWN_GROUP_WON"
    assert won.json()["question_number"] == 1

    _error(submit(client, second, 1, ["粒線體", "氧氣"]), 409, "QUESTION_ALREADY_TAKEN")
    assert _winner(container, activity, 1).group_name == "第一組"


def test_003_ac_004_group_question_needs_every_blank(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = _setup(client, container, clock, teacher_token)
    token = join_student(client, container, activity, "第一組", "小明")
    error = _error(submit(client, token, 1, ["葉綠體"]), 422, "INCOMPLETE_ANSWER")
    assert [d["message"] for d in error["details"]] == ["（2）尚未填寫"]
    assert _winner(container, activity, 1) is None


def test_003_ac_006_cannot_submit_after_end(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = _setup(client, container, clock, teacher_token)
    token = join_student(client, container, activity, "第一組", "小明")
    assert client.post("/api/teacher/buzz/end", headers=bearer(teacher_token)).status_code == 200
    error = _error(submit(client, token, 3, ["細胞膜"]), 409, "BUZZ_ENDED")
    assert error["message"] == "搶答已結束，無法再送出答案；請等待老師公布搶答結果。"
    assert _winner(container, activity, 3) is None


def test_003_ac_013_teammate_sees_own_group_won(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = _setup(client, container, clock, teacher_token)
    student_a = join_student(client, container, activity, "第一組", "學生A")
    student_b = join_student(client, container, activity, "第一組", "學生B")
    with client.websocket_connect("/ws") as ws:
        _auth(ws, student_b)
        assert submit(client, student_a, 3, ["細胞膜"]).status_code == 200
        event = ws.receive_json()
        assert event["type"] == "buzz.progress"
        third = event["payload"]["questions"][2]
        assert third == {
            "number": 3,
            "blank_labels": [None],
            "taken": True,
            "winner_group_name": "第一組",
        }
    sheet = client.get("/api/buzz/sheet", headers=bearer(student_b)).json()
    assert sheet["own_group_name"] == "第一組"
    assert sheet["questions"][2]["winner_group_name"] == "第一組"


def test_003_ac_014_students_outside_a_group_are_rejected(
    client: TestClient, container: Any, clock: Any, teacher_token: str, student_token: str
) -> None:
    activity = _setup(client, container, clock, teacher_token)
    _error(submit(client, student_token, 3, ["x"]), 409, "NOT_IN_GROUP")  # 從未加入

    leaver = join_student(client, container, activity, "第二組", "小華")
    assert client.post("/api/leave", headers=bearer(leaver)).status_code == 204
    _error(submit(client, leaver, 3, ["x"]), 409, "NOT_IN_GROUP")
    _error(client.get("/api/buzz/sheet", headers=bearer(leaver)), 409, "NOT_IN_GROUP")
    assert _winner(container, activity, 3) is None


def test_003_ac_015_blank_or_too_long_single_answer(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = _setup(client, container, clock, teacher_token)
    token = join_student(client, container, activity, "第一組", "小明")
    _error(submit(client, token, 4, ["   "]), 422, "INCOMPLETE_ANSWER")
    error = _error(submit(client, token, 4, ["字" * 201]), 422, "INVALID_ANSWER")
    assert [d["message"] for d in error["details"]] == ["答案超過 200 字"]
    assert _winner(container, activity, 4) is None
    assert submit(client, token, 4, ["字" * 200]).status_code == 200


def test_003_ac_016_sheet_has_numbers_and_labels_only(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = _setup(client, container, clock, teacher_token)
    token = join_student(client, container, activity, "第一組", "小明")
    response = client.get("/api/buzz/sheet", headers=bearer(token))
    assert response.status_code == 200
    body = response.json()
    assert [q["number"] for q in body["questions"]] == [1, 2, 3, 4, 5, 6]
    assert body["questions"][0]["blank_labels"] == [1, 2]
    assert body["questions"][3]["blank_labels"] == [None]
    for question in body["questions"]:
        assert set(question) == {"number", "blank_labels", "taken", "winner_group_name"}
    text = response.text
    for hint in QUESTION_TEXT_HINTS:
        assert hint not in text


def test_003_ac_017_own_group_cannot_change_answer(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = _setup(client, container, clock, teacher_token)
    first = join_student(client, container, activity, "第一組", "小明")
    teammate = join_student(client, container, activity, "第一組", "小華")
    assert submit(client, first, 5, ["原本的答案"]).status_code == 200
    for token in (first, teammate):
        error = _error(submit(client, token, 5, ["改過的答案"]), 409, "ALREADY_SUBMITTED")
        assert error["message"] == "本組已搶答成功這一題，答案不能修改；請選擇其他題目作答。"
    winner = _winner(container, activity, 5)
    assert winner.nickname == "小明"
    assert [answer.text for answer in winner.answers] == ["原本的答案"]


def test_003_ac_028_any_order_without_teacher(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = _setup(client, container, clock, teacher_token)
    token = join_student(client, container, activity, "第一組", "小明")
    assert submit(client, token, 6, ["第六題"]).status_code == 200
    assert submit(client, token, 2, ["甲", "乙"]).status_code == 200
    assert _winner(container, activity, 6).sequence == 1
    assert _winner(container, activity, 2).sequence == 2


def test_003_ac_029_other_group_sees_who_won_but_not_the_answer(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = _setup(client, container, clock, teacher_token)
    first = join_student(client, container, activity, "第一組", "小明")
    second = join_student(client, container, activity, "第二組", "小華")
    with client.websocket_connect("/ws") as ws:
        _auth(ws, second)
        assert submit(client, first, 1, ["ANSWER-第一組-1", "ANSWER-第一組-2"]).status_code == 200
        event = ws.receive_json()
        assert event["type"] == "buzz.progress"
        assert event["payload"]["questions"][0]["taken"] is True
        assert event["payload"]["questions"][0]["winner_group_name"] == "第一組"
        assert "ANSWER-" not in str(event)

        error = _error(submit(client, second, 1, ["我的", "答案"]), 409, "QUESTION_ALREADY_TAKEN")
        assert [d["message"] for d in error["details"]] == ["已被第一組搶答"]
        assert "ANSWER-" not in str(error)
    assert _winner(container, activity, 1).group_name == "第一組"


def test_003_teacher_cannot_submit_and_bad_body_is_rejected(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = _setup(client, container, clock, teacher_token)
    _error(submit(client, teacher_token, 3, ["老師"]), 403, "FORBIDDEN")
    token = join_student(client, container, activity, "第一組", "小明")
    bad = client.post(
        "/api/buzz/answers",
        json={"question_number": 3, "answers": [1, 2]},
        headers=bearer(token),
    )
    _error(bad, 422, "INVALID_REQUEST")
    missing = client.post("/api/buzz/answers", json={"answers": ["x"]}, headers=bearer(token))
    _error(missing, 422, "INVALID_REQUEST")
    assert _winner(container, activity, 3) is None
