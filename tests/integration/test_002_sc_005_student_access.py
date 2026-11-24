"""SC-005：學生對匯入與查看題目清單的存取一律被拒（含繞過畫面直接送出請求），且回應不含題目資訊。"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from conftest import SHEET_URL
from fastapi.testclient import TestClient

REQUESTS = [
    ("GET", "/api/teacher/questions", None),
    ("POST", "/api/teacher/questions/import", {"sheet_url": SHEET_URL}),
    ("POST", "/api/teacher/questions/import", {"sheet_url": "https://example.com"}),
    ("POST", "/api/teacher/questions/import", {}),
]


@pytest.mark.parametrize(("method", "path", "body"), REQUESTS)
def test_sc_005_student_is_always_rejected(
    seed_activity: Callable[..., Any],
    teacher_token: str,
    student_token: str,
    import_questions: Any,
    fake_gateway: Any,
    container: Any,
    client: TestClient,
    auth_header: Callable[[str], dict[str, str]],
    method: str,
    path: str,
    body: dict[str, str] | None,
) -> None:
    activity = seed_activity(["第一組", "第二組"])
    assert import_questions(teacher_token).status_code == 200  # 已有題目
    before = container.question_repository.find_by_activity(activity.activity_id)
    fetches = fake_gateway.fetch_count

    response = client.request(method, path, json=body, headers=auth_header(student_token))

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"
    assert set(response.json()) == {"error"}
    for word in ("question_set", "學習單", "worksheet", "SINGLE"):
        assert word not in response.text
    # 學生的請求不會讀取試算表，也不會改變題目
    assert fake_gateway.fetch_count == fetches
    assert container.question_repository.find_by_activity(activity.activity_id) is before
