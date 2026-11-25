"""子功能 003 的 HTTP 契約測試（specs/003-buzz-realtime-sync/contracts/http-api.md；tasks T017）。

`PROTECTED_ENDPOINTS` 列出 003 的受保護端點，每個都以 `test_003_unauthorized_requests_rejected`
驗證未授權請求會被拒絕（憲章原則 IV）；後續 Phase 建立端點時加入清單（T027、T036、T044）。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient
from support.buzz_helpers import (
    bearer,
    find_answer_leaks,
    join_student,
    prepare_activity,
    start_buzz,
)

from quiz_app.domain.buzz import BlankAnswer, Submission
from quiz_app.domain.enums import Role

ACTIVITY_STATE_KEYS = {"activity_id", "join_code", "status", "version", "results_available"}
MARKER = "ANSWER-MARKER-CONTRACT"


@dataclass(frozen=True)
class Endpoint:
    method: str
    path: str
    role: Role
    body: dict[str, object] | None = None

    def call(self, client: TestClient, headers: dict[str, str]) -> Any:
        return client.request(self.method, self.path, json=self.body, headers=headers)


PROTECTED_ENDPOINTS = [
    Endpoint("POST", "/api/teacher/buzz/start", Role.TEACHER),
    Endpoint("POST", "/api/teacher/buzz/end", Role.TEACHER),
    # T027（US2）
    Endpoint("GET", "/api/buzz/sheet", Role.STUDENT),
    Endpoint("POST", "/api/buzz/answers", Role.STUDENT, {"question_number": 4, "answers": ["x"]}),
    # T036（US4）
    Endpoint("GET", "/api/teacher/buzz/board", Role.TEACHER),
]
PROGRESS_QUESTION_KEYS = {"number", "blank_labels", "taken", "winner_group_name"}


def _assert_error(response: Any, status: int, code: str) -> None:
    assert response.status_code == status
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message", "details"}
    assert body["error"]["code"] == code
    assert isinstance(body["error"]["message"], str) and body["error"]["message"]
    assert isinstance(body["error"]["details"], list)


def test_003_start_and_end_return_activity_state(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    prepare_activity(container, clock)
    started = start_buzz(client, teacher_token)
    assert started.status_code == 200
    assert set(started.json()) == {"activity"}
    assert set(started.json()["activity"]) == ACTIVITY_STATE_KEYS
    assert started.json()["activity"]["status"] == "IN_PROGRESS"
    assert started.json()["activity"]["results_available"] is False

    ended = client.post("/api/teacher/buzz/end", headers=bearer(teacher_token))
    assert ended.status_code == 200
    assert set(ended.json()["activity"]) == ACTIVITY_STATE_KEYS
    assert ended.json()["activity"]["status"] == "ENDED"
    assert ended.json()["activity"]["results_available"] is True


def test_003_error_responses_use_common_format(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    _assert_error(start_buzz(client, teacher_token), 409, "NO_CURRENT_ACTIVITY")
    prepare_activity(container, clock)
    _assert_error(
        client.post("/api/teacher/buzz/end", headers=bearer(teacher_token)),
        409,
        "ACTIVITY_NOT_IN_PROGRESS",
    )
    start_buzz(client, teacher_token)
    response = start_buzz(client, teacher_token)
    _assert_error(response, 409, "BUZZ_ALREADY_STARTED")
    assert response.json()["error"]["details"] == [
        {"field": "status", "message": "目前階段：進行中"}
    ]


def _running_quiz_with_winner(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> tuple[Any, str]:
    """搶答進行中且第二組已搶到第 3 題；送出答案的端點在 T030 才建立，因此直接寫入作答總覽。"""
    activity = prepare_activity(container, clock)
    student = join_student(client, container, activity, "第一組", "小明")
    assert start_buzz(client, teacher_token).status_code == 200
    board = container.buzz_repository.find_by_activity(activity.activity_id)
    second = activity.groups[1]
    board.record(
        Submission(
            submission_id=str(uuid.uuid4()),
            activity_id=activity.activity_id,
            question_number=3,
            group_id=second.group_id,
            group_name=second.name,
            session_token="seeded-session",
            nickname="小華",
            answers=[BlankAnswer(None, MARKER)],
            received_at=clock.now(),
            sequence=board.next_sequence(),
        )
    )
    return activity, student


def _snapshot(container: Any, activity: Any) -> tuple[object, ...]:
    board = container.buzz_repository.find_by_activity(activity.activity_id)
    winners = sum(1 for result in board.results() if result.winner is not None)
    return activity.status, activity.version, board.version, winners


@pytest.mark.parametrize(
    "endpoint", PROTECTED_ENDPOINTS, ids=[f"{e.method} {e.path}" for e in PROTECTED_ENDPOINTS]
)
def test_003_unauthorized_requests_rejected(
    endpoint: Endpoint, client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    """憲章原則 IV：沒有 token → 401；角色不符 → 403；回應不含答案，狀態不變。"""
    activity, student = _running_quiz_with_winner(client, container, clock, teacher_token)
    wrong_role_token = student if endpoint.role is Role.TEACHER else teacher_token
    before = _snapshot(container, activity)

    missing = endpoint.call(client, {})
    _assert_error(missing, 401, "UNAUTHENTICATED")
    assert find_answer_leaks(missing.json(), [MARKER]) == []

    wrong_role = endpoint.call(client, bearer(wrong_role_token))
    _assert_error(wrong_role, 403, "FORBIDDEN")
    assert find_answer_leaks(wrong_role.json(), [MARKER]) == []

    assert _snapshot(container, activity) == before


# ---------- T027（US2）：學生的作答表與送出答案 ----------


def test_003_submit_answer_success_shape(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    token = join_student(client, container, activity, "第一組", "小明")
    start_buzz(client, teacher_token)
    response = client.post(
        "/api/buzz/answers",
        json={"question_number": 1, "answers": ["葉綠體", "二氧化碳"]},
        headers=bearer(token),
    )
    assert response.status_code == 200
    assert response.json() == {"question_number": 1, "status": "OWN_GROUP_WON", "version": 2}


def test_003_sheet_matches_buzz_progress_view(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    token = join_student(client, container, activity, "第二組", "小華")
    start_buzz(client, teacher_token)
    body = client.get("/api/buzz/sheet", headers=bearer(token)).json()
    assert set(body) == {"activity_id", "version", "status", "own_group_name", "questions"}
    assert body["activity_id"] == activity.activity_id
    assert body["version"] == 1
    assert body["status"] == "IN_PROGRESS"
    assert body["own_group_name"] == "第二組"
    for question in body["questions"]:
        assert set(question) == PROGRESS_QUESTION_KEYS
    assert body["questions"][0] == {
        "number": 1,
        "blank_labels": [1, 2],
        "taken": False,
        "winner_group_name": None,
    }


def test_003_submit_check_order(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    """contracts 檢查順序：身分（1）先於請求格式（2）；活動階段（4）先於題號（6）。"""
    activity = prepare_activity(container, clock)
    bad_body = client.post(
        "/api/buzz/answers", json={"answers": "not-a-list"}, headers=bearer(teacher_token)
    )
    _assert_error(bad_body, 403, "FORBIDDEN")

    token = join_student(client, container, activity, "第一組", "小明")
    preparing = client.post(
        "/api/buzz/answers",
        json={"question_number": 99, "answers": ["x"]},
        headers=bearer(token),
    )
    _assert_error(preparing, 409, "BUZZ_NOT_STARTED")

    start_buzz(client, teacher_token)
    missing = client.post(
        "/api/buzz/answers",
        json={"question_number": 99, "answers": ["x"]},
        headers=bearer(token),
    )
    _assert_error(missing, 404, "QUESTION_NOT_FOUND")
    assert missing.json()["error"]["details"][0]["field"] == "question_number"


# ---------- T036（US4）：老師的作答總覽 ----------


def test_003_board_matches_contract(
    client: TestClient, container: Any, clock: Any, teacher_token: str
) -> None:
    activity = prepare_activity(container, clock)
    token = join_student(client, container, activity, "第一組", "小明")
    start_buzz(client, teacher_token)
    client.post(
        "/api/buzz/answers",
        json={"question_number": 1, "answers": ["葉綠體", "二氧化碳"]},
        headers=bearer(token),
    )

    response = client.get("/api/teacher/buzz/board", headers=bearer(teacher_token))
    assert response.status_code == 200
    assert set(response.json()) == {"board"}
    board = response.json()["board"]
    assert set(board) == {"activity", "activity_id", "version", "groups", "questions"}
    assert set(board["activity"]) == ACTIVITY_STATE_KEYS
    assert board["activity"]["results_available"] is False
    assert board["activity_id"] == activity.activity_id
    assert board["version"] == 2
    for group in board["groups"]:
        assert set(group) == {"group_id", "name"}
    for question in board["questions"]:
        assert set(question) == {
            "number",
            "kind",
            "blank_labels",
            "taken",
            "winner_group_name",
            "winner",
        }
    first, second = board["questions"][:2]
    assert first["kind"] == "GROUP"
    assert set(first["winner"]) == {
        "group_id",
        "group_name",
        "nickname",
        "answers",
        "received_at",
        "sequence",
    }
    assert first["winner"]["answers"] == [
        {"label": 1, "text": "葉綠體"},
        {"label": 2, "text": "二氧化碳"},
    ]
    assert second == {
        "number": 2,
        "kind": "GROUP",
        "blank_labels": [1, 2],
        "taken": False,
        "winner_group_name": None,
        "winner": None,
    }
