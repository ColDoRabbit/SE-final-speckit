"""可見性整合測試：搶答結束前學生看不到任何答案與其他組的作答狀況（tasks T033、T062）。

對應 FR-011 ~ FR-015；AC-005、AC-018、AC-019、AC-023、AC-029；SC-003；research R-25、R-37。

各組以含唯一標記字串的答案送出，再以 `find_answer_leaks` 掃描學生收到的所有推播與回應：
不得出現答案欄位（`answers`、`answer`、`text`），也不得出現任何標記字串（包括本組自己的答案）；
再以 `find_status_leaks` 確認沒有其他組的作答狀況（`taken`、`winner_group_name`、`submissions` 等
欄位或其他組的組別名稱）。其他組送出時，學生的連線必須沒有收到任何事件（2026-11-29 修正）。
對照組以 `BuzzBoard.to_result_payload()` 證明同一份資料確實含有標記，掃描方法有效。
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

OWN_MARKER = "ANSWER-MARKER-第一組"
OTHER_MARKERS = ("ANSWER-MARKER-第二組-1", "ANSWER-MARKER-第二組-2")
LONG_MARKER = "ANSWER-MARKER-太長"
MARKERS = (OWN_MARKER, *OTHER_MARKERS, LONG_MARKER)
BOARD_PATH = "/api/teacher/buzz/board"
OTHER_GROUPS = ("第二組", "第三組")  # 從第一組（學生 A）的角度，其他組的組別名稱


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


def _connect(ws: Any, token: str) -> list[dict[str, Any]]:
    """認證並取回連線快照（`activity.state_changed`、本組的 `buzz.progress`）。"""
    ws.send_json({"type": "auth", "payload": {"token": token}})
    assert ws.receive_json()["type"] == "auth.ok"
    return _drain(ws)


def _sheet(client: TestClient, token: str) -> Any:
    response = client.get("/api/buzz/sheet", headers=bearer(token))
    assert response.status_code == 200, response.text
    return response


def test_003_ac_018_student_receives_no_answers(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    """AC-018、SC-003（2026-11-29，research R-37）：結束前學生收到的推播與回應都沒有其他組的資訊。

    包括答案、其他組是否作答、是否已被搶答與由哪一組搶到；另確認其他組送出時沒有任何推播。
    """
    quiz = _Quiz(client, container, clock, teacher_token)
    responses: list[Any] = []
    with client.websocket_connect("/ws") as ws:
        messages = _connect(ws, quiz.student_a)

        own = submit(client, quiz.student_a, 3, [OWN_MARKER])
        assert own.status_code == 200
        messages += _drain(ws)
        other = submit(client, quiz.student_b, 1, list(OTHER_MARKERS))
        assert other.status_code == 200
        assert _drain(ws) == []  # 第二組送出時，第一組沒有收到任何事件
        late = submit(client, quiz.student_a, 1, ["第一組也想要", "第一題"])
        assert late.status_code == 200  # 已被第二組搶答，仍照常送出
        messages += _drain(ws)
        again = submit(client, quiz.student_a, 3, [OWN_MARKER + "-修改"])
        assert again.json()["error"]["code"] == "ALREADY_SUBMITTED"
        too_long = submit(client, quiz.student_a, 4, [LONG_MARKER + "字" * 200])
        assert too_long.json()["error"]["code"] == "INVALID_ANSWER"
        incomplete = submit(client, quiz.student_a, 2, ["只填一格"])
        assert incomplete.json()["error"]["code"] == "INCOMPLETE_ANSWER"
        responses += [own, late, again, too_long, incomplete]
        messages += _drain(ws)

    progress = [m for m in messages if m["type"] == "buzz.progress"]
    assert len(progress) == 3  # 連線快照（AC-022）＋本組兩次送出各一次
    assert [m["payload"]["version"] for m in progress] == [1, 2, 3]
    assert [q["submitted"] for q in progress[-1]["payload"]["questions"]] == [
        True,
        False,
        True,
        False,
        False,
        False,
    ]
    assert all(m["type"] != "buzz.board" for m in messages)  # 學生收不到老師的總覽
    assert find_answer_leaks(messages, MARKERS) == []
    assert find_status_leaks(messages, OTHER_GROUPS) == []

    for path in ("/api/buzz/sheet", "/api/sessions/me", "/api/buzz/results"):
        response = client.get(path, headers=bearer(quiz.student_a))
        assert response.status_code == (409 if path.endswith("results") else 200), path
        responses.append(response)
    for response in responses:
        body = response.json()
        assert find_answer_leaks(body, MARKERS) == [], response.request.url
        assert find_status_leaks(body, OTHER_GROUPS) == [], response.request.url


def test_003_ac_018_other_groups_submissions_do_not_change_the_sheet(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    """FR-013（research R-37）：其他組送出前後，本組的作答表（含 version）完全相同，也沒有推播。"""
    quiz = _Quiz(client, container, clock, teacher_token)
    third = join_student(client, container, quiz.activity, "第三組", "小英")
    before = _sheet(client, quiz.student_a).json()
    with client.websocket_connect("/ws") as ws_a, client.websocket_connect("/ws") as ws_c:
        _connect(ws_a, quiz.student_a)
        _connect(ws_c, third)
        for number, answers in [(1, list(OTHER_MARKERS)), (3, ["X"]), (5, ["Y"])]:
            assert submit(client, quiz.student_b, number, answers).status_code == 200
        assert _drain(ws_a) == []
        assert _drain(ws_c) == []
    assert _sheet(client, quiz.student_a).json() == before
    assert _sheet(client, third).json()["version"] == 1


def test_003_ac_029_winner_and_loser_get_identical_responses(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    """FR-011、AC-029：搶答成功與未搶答成功的送出回應，看不出差別。"""
    quiz = _Quiz(client, container, clock, teacher_token)
    won = submit(client, quiz.student_b, 1, list(OTHER_MARKERS))
    lost = submit(client, quiz.student_a, 1, ["慢了一步", "還是送出"])
    assert won.status_code == lost.status_code == 200
    assert won.json() == lost.json() == {"question_number": 1, "status": "SUBMITTED", "version": 2}
    assert quiz.board.winner_of(1).group_name == "第二組"


def test_003_ac_023_late_joiner_sees_only_own_group(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    """AC-023：中途加入第三組的學生看不出第一、二組已送出第 1 題。"""
    quiz = _Quiz(client, container, clock, teacher_token)
    assert submit(client, quiz.student_a, 1, ["甲", "乙"]).status_code == 200
    assert submit(client, quiz.student_b, 1, list(OTHER_MARKERS)).status_code == 200

    newcomer = join_student(client, container, quiz.activity, "第三組", "新同學")
    sheet = _sheet(client, newcomer).json()
    with client.websocket_connect("/ws") as ws:
        snapshot = _connect(ws, newcomer)
    assert sheet["questions"][0]["submitted"] is False
    assert sheet["version"] == 1
    progress = [m for m in snapshot if m["type"] == "buzz.progress"]
    assert [q["submitted"] for q in progress[0]["payload"]["questions"]] == [False] * 6
    others = ("第一組", "第二組")
    assert find_status_leaks([sheet, snapshot], others) == []
    assert find_answer_leaks([sheet, snapshot], MARKERS) == []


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
    # 其他組作答資訊的掃描同樣有效：老師總覽含 submissions 與其他組的組別名稱。
    teacher_view = client.get(BOARD_PATH, headers=bearer(teacher_token)).json()
    leaks = find_status_leaks(teacher_view, OTHER_GROUPS)
    assert "$.board.questions[0].submissions" in leaks
    assert any(path.endswith("group_name") for path in leaks)


def test_003_teacher_push_contains_answers_but_students_do_not(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    """FR-014：老師的 buzz.board 含答案；其他組的學生不會因這次送出收到任何事件。"""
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
    assert student_messages == []  # 第二組送出，只推播給第二組與老師（research R-37）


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
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    """AC-019：學生要求老師的作答總覽被拒絕（403），回應不含任何答案。"""
    quiz = _Quiz(client, container, clock, teacher_token)
    assert submit(client, quiz.student_b, 1, list(OTHER_MARKERS)).status_code == 200
    response = client.get(BOARD_PATH, headers=bearer(quiz.student_a))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"
    assert find_answer_leaks(response.json(), MARKERS) == []
