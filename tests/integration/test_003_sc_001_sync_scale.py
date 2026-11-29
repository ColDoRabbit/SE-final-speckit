"""SC-001／SC-004 測試：40 名學生、6 組的活動中，階段切換與搶答結果準時送達（tasks T049）。

- SC-001：開始與結束搶答時，100% 已連線的學生與老師在 5 秒內收到對應的 `activity.state_changed`。
- SC-004：送出答案的 HTTP 往返 < 2 秒；推播在 5 秒內到達老師與同組學生；其他組的學生不會收到
  （2026-11-29 修正，research R-37）。
"""

from __future__ import annotations

import time
from contextlib import ExitStack
from typing import Any

from fastapi.testclient import TestClient
from support.buzz_helpers import bearer, join_student, prepare_activity, start_buzz, submit

GROUPS = [f"第{n}組" for n in "一二三四五六"]
STUDENTS = 40
SYNC_LIMIT_SECONDS = 5.0
SUBMIT_LIMIT_SECONDS = 2.0


def _connect(stack: ExitStack, client: TestClient, token: str) -> Any:
    """連線、認證並讀掉初始快照（以未知訊息的錯誤回覆作為結尾）。"""
    ws = stack.enter_context(client.websocket_connect("/ws"))
    ws.send_json({"type": "auth", "payload": {"token": token}})
    assert ws.receive_json()["type"] == "auth.ok"
    ws.send_json({"type": "probe", "payload": {}})
    while ws.receive_json().get("payload", {}).get("code") != "UNKNOWN_MESSAGE":
        pass
    return ws


def _next_of_type(ws: Any, event_type: str) -> dict[str, Any]:
    while True:
        message: dict[str, Any] = ws.receive_json()
        if message["type"] == event_type:
            return message


def test_003_sc_001_sc_004_forty_students_six_groups(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock, groups=GROUPS)
    students = [
        (join_student(client, container, activity, GROUPS[i % 6], f"學生{i}"), GROUPS[i % 6])
        for i in range(STUDENTS)
    ]

    with ExitStack() as stack:
        teacher_ws = _connect(stack, client, teacher_token)
        student_ws = [_connect(stack, client, token) for token, _ in students]

        # SC-001：開始搶答
        began = time.monotonic()
        assert start_buzz(client, teacher_token).status_code == 200
        for ws in [teacher_ws, *student_ws]:
            assert _next_of_type(ws, "activity.state_changed")["payload"]["status"] == "IN_PROGRESS"
        assert time.monotonic() - began < SYNC_LIMIT_SECONDS
        # 開始時也推播了尚無作答的總覽與作答表，先讀掉
        _next_of_type(teacher_ws, "buzz.board")
        for ws in student_ws:
            _next_of_type(ws, "buzz.progress")

        # SC-004：送出答案的往返時間與推播到達時間
        sender, sender_group = students[0]
        sent = time.monotonic()
        response = submit(client, sender, 3, ["細胞膜"])
        assert response.status_code == 200
        assert time.monotonic() - sent < SUBMIT_LIMIT_SECONDS

        board = _next_of_type(teacher_ws, "buzz.board")
        assert board["payload"]["questions"][2]["winner_group_name"] == sender_group
        teammates = [
            ws for ws, (_, group) in zip(student_ws, students, strict=True) if group == sender_group
        ]
        assert len(teammates) >= 6
        others = [ws for ws in student_ws if ws not in teammates]
        for ws in teammates:
            progress = _next_of_type(ws, "buzz.progress")
            assert progress["payload"]["questions"][2]["submitted"] is True
        assert time.monotonic() - sent < SYNC_LIMIT_SECONDS

        # SC-001：結束搶答
        ended = time.monotonic()
        assert (
            client.post("/api/teacher/buzz/end", headers=bearer(teacher_token)).status_code == 200
        )
        for ws in [teacher_ws, *teammates]:
            state = _next_of_type(ws, "activity.state_changed")["payload"]
            assert state["status"] == "ENDED"
            assert state["results_available"] is True
        # 其他組的學生沒有因這次送出收到任何事件：下一則訊息直接是結束搶答（research R-37）
        for ws in others:
            message = ws.receive_json()
            assert message["type"] == "activity.state_changed", message
            assert message["payload"]["status"] == "ENDED"
        assert time.monotonic() - ended < SYNC_LIMIT_SECONDS
