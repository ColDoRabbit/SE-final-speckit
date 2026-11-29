"""US5 整合測試：活動階段即時同步與搶答結果（tasks T042、T064）。

對應 FR-003、FR-004、FR-012、FR-015、FR-016、FR-018；AC-005、AC-007、AC-022 ~ AC-027、AC-031。
"""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient
from support.buzz_helpers import (
    bearer,
    find_answer_leaks,
    find_status_leaks,
    join_student,
    prepare_activity,
    start_buzz,
    submit,
)

RESULTS_PATH = "/api/buzz/results"
BOARD_PATH = "/api/teacher/buzz/board"
MARKER = "ANSWER-MARKER-結果"


def _drain(ws: Any) -> list[dict[str, Any]]:
    """取出目前已送達的所有訊息：送出未知訊息，讀到它的錯誤回覆為止。"""
    ws.send_json({"type": "probe", "payload": {}})
    messages: list[dict[str, Any]] = []
    while True:
        message = ws.receive_json()
        if message["type"] == "error" and message["payload"].get("code") == "UNKNOWN_MESSAGE":
            return messages
        messages.append(message)


def _connect(ws: Any, token: str) -> list[dict[str, Any]]:
    """認證並回傳連線時收到的初始快照。"""
    ws.send_json({"type": "auth", "payload": {"token": token}})
    assert ws.receive_json()["type"] == "auth.ok"
    return _drain(ws)


def _end(client: TestClient, teacher: str) -> None:
    assert client.post("/api/teacher/buzz/end", headers=bearer(teacher)).status_code == 200


def _new_activity(client: TestClient, teacher: str) -> Any:
    response = client.post(
        "/api/teacher/activities",
        json={"group_names": ["甲組", "乙組"], "confirm_end_current": True},
        headers=bearer(teacher),
    )
    assert response.status_code == 201, response.text
    return response.json()["activity"]


def test_003_ac_005_results_only_after_the_end(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    first = join_student(client, container, activity, "第一組", "小明")
    second = join_student(client, container, activity, "第二組", "小華")
    start_buzz(client, teacher_token)
    assert submit(client, second, 3, [MARKER]).status_code == 200

    during = client.get(RESULTS_PATH, headers=bearer(first))
    assert during.status_code == 409
    assert during.json()["error"]["code"] == "RESULTS_NOT_AVAILABLE"
    assert find_answer_leaks(during.json(), [MARKER]) == []

    _end(client, teacher_token)
    after = client.get(RESULTS_PATH, headers=bearer(first))
    assert after.status_code == 200
    assert find_answer_leaks(after.json(), [MARKER]) != []  # 對照組：結束後才看得到答案


def test_003_ac_007_results_list_every_question(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    first = join_student(client, container, activity, "第一組", "小明")
    third = join_student(client, container, activity, "第三組", "小美")
    start_buzz(client, teacher_token)
    submit(client, first, 1, ["葉綠體", "二氧化碳"])
    submit(client, third, 4, ["粒線體"])
    _end(client, teacher_token)

    result = client.get(RESULTS_PATH, headers=bearer(first)).json()
    assert result["activity_id"] == activity.activity_id
    assert [q["number"] for q in result["questions"]] == [1, 2, 3, 4, 5, 6]
    assert result["questions"][0] == {
        "number": 1,
        "kind": "GROUP",
        "winner_group_name": "第一組",
        "answers": [{"label": 1, "text": "葉綠體"}, {"label": 2, "text": "二氧化碳"}],
    }
    assert result["questions"][3]["winner_group_name"] == "第三組"
    assert result["questions"][3]["answers"] == [{"label": None, "text": "粒線體"}]
    for untaken in (result["questions"][1], result["questions"][2]):
        assert untaken["winner_group_name"] is None
        assert untaken["answers"] is None
    # 結果不含送出者暱稱與 session（research R-25）
    assert "小明" not in str(result)
    assert first not in str(result)


def test_003_ac_031_results_only_contain_the_winner(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    """AC-031（2026-11-29，research R-37）：結果只含每題搶答成功的作答，未搶答成功的不出現。"""
    activity = prepare_activity(container, clock)
    first = join_student(client, container, activity, "第一組", "小明")
    second = join_student(client, container, activity, "第二組", "小華")
    start_buzz(client, teacher_token)
    assert submit(client, first, 3, ["WINNER-MARKER"]).status_code == 200
    assert submit(client, second, 3, ["LOSER-MARKER"]).status_code == 200
    _end(client, teacher_token)

    for token in (first, second):
        result = client.get(RESULTS_PATH, headers=bearer(token)).json()
        third = result["questions"][2]
        assert third["winner_group_name"] == "第一組"
        assert third["answers"] == [{"label": None, "text": "WINNER-MARKER"}]
        assert "LOSER-MARKER" not in str(result)
    board = client.get(BOARD_PATH, headers=bearer(teacher_token)).json()["board"]
    assert board["questions"][2]["winner"]["answers"][0]["text"] == "WINNER-MARKER"


def test_003_ac_022_reconnect_gets_current_state(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    student = join_student(client, container, activity, "第一組", "小明")
    start_buzz(client, teacher_token)
    submit(client, student, 3, ["細胞膜"])

    with client.websocket_connect("/ws") as ws:
        snapshot = _connect(ws, student)
    assert [m["type"] for m in snapshot] == ["activity.state_changed", "buzz.progress"]
    assert snapshot[0]["payload"]["status"] == "IN_PROGRESS"
    sheet = client.get("/api/buzz/sheet", headers=bearer(student)).json()
    assert {k: v for k, v in sheet.items() if k not in ("status", "own_group_name")} == snapshot[1][
        "payload"
    ]
    assert find_answer_leaks(snapshot, ["細胞膜"]) == []
    assert find_status_leaks(snapshot, ["第二組", "第三組"]) == []

    with client.websocket_connect("/ws") as ws:
        teacher_snapshot = _connect(ws, teacher_token)
    assert [m["type"] for m in teacher_snapshot] == [
        "activity.state_changed",
        "roster.updated",
        "buzz.board",
    ]
    board = client.get(BOARD_PATH, headers=bearer(teacher_token)).json()["board"]
    assert {k: v for k, v in board.items() if k != "activity"} == teacher_snapshot[2]["payload"]


def test_003_snapshot_before_start_has_no_buzz_events(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    student = join_student(client, container, activity, "第一組", "小明")
    with client.websocket_connect("/ws") as ws:
        assert [m["type"] for m in _connect(ws, student)] == ["activity.state_changed"]
    with client.websocket_connect("/ws") as ws:
        assert [m["type"] for m in _connect(ws, teacher_token)] == [
            "activity.state_changed",
            "roster.updated",
        ]


def test_003_ac_023_late_joiner_sees_current_state(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    early = join_student(client, container, activity, "第一組", "小明")
    start_buzz(client, teacher_token)
    submit(client, early, 2, ["甲", "乙"])

    late = join_student(client, container, activity, "第二組", "遲到的小華")
    sheet = client.get("/api/buzz/sheet", headers=bearer(late)).json()
    assert sheet["status"] == "IN_PROGRESS"
    assert sheet["own_group_name"] == "第二組"
    # 2026-11-29（research R-37）：看不出第一組已送出第 2 題，只有本組的狀態
    assert [q["submitted"] for q in sheet["questions"]] == [False] * 6
    assert sheet["version"] == 1
    assert "第一組" not in str(sheet)


def test_003_ac_024_teacher_sees_results_until_new_activity(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    student = join_student(client, container, activity, "第一組", "小明")
    start_buzz(client, teacher_token)
    submit(client, student, 5, ["酵素"])
    _end(client, teacher_token)

    current = client.get("/api/teacher/activity", headers=bearer(teacher_token)).json()
    assert current == {"activity": None}
    board = client.get(BOARD_PATH, headers=bearer(teacher_token)).json()["board"]
    assert board["activity"]["activity_id"] == activity.activity_id
    assert board["activity"]["status"] == "ENDED"
    assert board["activity"]["results_available"] is True
    assert board["questions"][4]["winner"]["answers"] == [{"label": None, "text": "酵素"}]
    with client.websocket_connect("/ws") as ws:
        assert [m["type"] for m in _connect(ws, teacher_token)] == ["buzz.board"]

    _new_activity(client, teacher_token)
    assert client.get(BOARD_PATH, headers=bearer(teacher_token)).json() == {"board": None}


def test_003_ac_025_ended_while_preparing_keeps_001_behavior(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    student = join_student(client, container, activity, "第一組", "小明")
    with client.websocket_connect("/ws") as ws:
        _connect(ws, student)
        _new_activity(client, teacher_token)
        state = ws.receive_json()
    assert state["type"] == "activity.state_changed"
    assert state["payload"]["status"] == "ENDED"
    assert state["payload"]["results_available"] is False
    response = client.get(RESULTS_PATH, headers=bearer(student))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "RESULTS_NOT_AVAILABLE"


def test_003_ac_026_new_activity_during_quiz_shows_results(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    student = join_student(client, container, activity, "第一組", "小明")
    start_buzz(client, teacher_token)
    submit(client, student, 6, ["第六題的答案"])
    with client.websocket_connect("/ws") as ws:
        _connect(ws, student)
        _new_activity(client, teacher_token)
        state = ws.receive_json()
    assert state["payload"]["activity_id"] == activity.activity_id
    assert state["payload"]["status"] == "ENDED"
    assert state["payload"]["results_available"] is True

    result = client.get(RESULTS_PATH, headers=bearer(student))
    assert result.status_code == 200
    assert result.json()["questions"][5]["answers"] == [{"label": None, "text": "第六題的答案"}]


def test_003_ac_027_new_activity_starts_without_answers(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    old = prepare_activity(container, clock)
    old_student = join_student(client, container, old, "第一組", "小明")
    start_buzz(client, teacher_token)
    submit(client, old_student, 1, ["舊活動", "的答案"])
    _end(client, teacher_token)

    new = prepare_activity(container, clock)
    new_student = join_student(client, container, new, "第一組", "小華")
    assert start_buzz(client, teacher_token).status_code == 200
    sheet = client.get("/api/buzz/sheet", headers=bearer(new_student)).json()
    assert sheet["activity_id"] == new.activity_id
    assert all(question["submitted"] is False for question in sheet["questions"])
    board = client.get(BOARD_PATH, headers=bearer(teacher_token)).json()["board"]
    assert board["activity_id"] == new.activity_id
    assert all(question["winner"] is None for question in board["questions"])
    assert all(question["submissions"] == [] for question in board["questions"])
    assert "舊活動" not in str(board)
    # 舊活動的結果仍保留給舊活動的學生
    old_result = client.get(RESULTS_PATH, headers=bearer(old_student)).json()
    assert old_result["questions"][0]["winner_group_name"] == "第一組"


def test_003_student_who_left_cannot_get_results(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    """學生在結果畫面按「離開」後視為未加入：重新整理時回到加入畫面（analyze U1）。"""
    activity = prepare_activity(container, clock)
    student = join_student(client, container, activity, "第一組", "小明")
    start_buzz(client, teacher_token)
    _end(client, teacher_token)
    assert client.get(RESULTS_PATH, headers=bearer(student)).status_code == 200

    assert client.post("/api/leave", headers=bearer(student)).status_code == 204
    response = client.get(RESULTS_PATH, headers=bearer(student))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "NOT_IN_GROUP"
    with client.websocket_connect("/ws") as ws:
        assert _connect(ws, student) == []  # 已離開：沒有任何快照
