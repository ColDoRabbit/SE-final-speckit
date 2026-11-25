"""US4 整合測試：老師即時掌握作答狀況（FR-014；AC-020、AC-021；tasks T035）。"""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient
from support.buzz_helpers import bearer, join_student, prepare_activity, start_buzz, submit

BOARD_PATH = "/api/teacher/buzz/board"


def _drain(ws: Any) -> list[dict[str, Any]]:
    ws.send_json({"type": "probe", "payload": {}})
    messages: list[dict[str, Any]] = []
    while True:
        message = ws.receive_json()
        if message["type"] == "error" and message["payload"].get("code") == "UNKNOWN_MESSAGE":
            return messages
        messages.append(message)


def test_003_ac_020_teacher_sees_new_winner_live(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    third = join_student(client, container, activity, "第三組", "小美")
    assert start_buzz(client, teacher_token).status_code == 200
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "payload": {"token": teacher_token}})
        _drain(ws)

        assert submit(client, third, 2, [" 胞器 ", "核糖體"]).status_code == 200

        messages = _drain(ws)
    assert [m["type"] for m in messages] == ["buzz.board"]
    question = messages[0]["payload"]["questions"][1]
    assert question["taken"] is True
    assert question["winner_group_name"] == "第三組"
    winner = question["winner"]
    assert set(winner) == {
        "group_id",
        "group_name",
        "nickname",
        "answers",
        "received_at",
        "sequence",
    }
    assert winner["group_name"] == "第三組"
    assert winner["nickname"] == "小美"
    assert winner["answers"] == [{"label": 1, "text": "胞器"}, {"label": 2, "text": "核糖體"}]
    assert winner["received_at"].endswith("Z")
    assert winner["sequence"] == 1
    assert "session_token" not in str(messages)
    assert third not in str(messages)


def test_003_ac_021_board_after_refresh_matches_latest_push(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    first = join_student(client, container, activity, "第一組", "小明")
    second = join_student(client, container, activity, "第二組", "小華")
    assert start_buzz(client, teacher_token).status_code == 200
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "payload": {"token": teacher_token}})
        _drain(ws)
        assert submit(client, first, 1, ["葉綠體", "二氧化碳"]).status_code == 200
        assert submit(client, second, 3, ["細胞膜"]).status_code == 200
        latest = _drain(ws)[-1]["payload"]

    response = client.get(BOARD_PATH, headers=bearer(teacher_token))
    assert response.status_code == 200
    board = response.json()["board"]
    assert board["activity"]["activity_id"] == activity.activity_id
    assert board["activity"]["status"] == "IN_PROGRESS"
    assert {key: value for key, value in board.items() if key != "activity"} == latest
    # 各組作答狀況需要所有組別，包括尚未搶到題目的第三組（AC-021）
    assert [group["name"] for group in board["groups"]] == ["第一組", "第二組", "第三組"]
    assert [q["winner_group_name"] for q in board["questions"]] == [
        "第一組",
        None,
        "第二組",
        None,
        None,
        None,
    ]


def test_003_board_is_null_before_start(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    assert client.get(BOARD_PATH, headers=bearer(teacher_token)).json() == {"board": None}
    prepare_activity(container, clock)
    assert client.get(BOARD_PATH, headers=bearer(teacher_token)).json() == {"board": None}


def test_003_board_remains_after_end(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    """FR-016：結束後仍回傳該活動的總覽（建立新活動後的行為由 US5 驗證）。"""
    activity = prepare_activity(container, clock)
    token = join_student(client, container, activity, "第一組", "小明")
    start_buzz(client, teacher_token)
    submit(client, token, 4, ["粒線體"])
    assert client.post("/api/teacher/buzz/end", headers=bearer(teacher_token)).status_code == 200

    board = client.get(BOARD_PATH, headers=bearer(teacher_token)).json()["board"]
    assert board["activity"]["status"] == "ENDED"
    assert board["activity"]["results_available"] is True
    assert board["questions"][3]["winner"]["answers"] == [{"label": None, "text": "粒線體"}]
