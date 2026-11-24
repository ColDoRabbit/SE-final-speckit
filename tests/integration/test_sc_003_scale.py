"""SC-003 規模測試：40 個獨立學生身分分散 6 組時，人數 100% 相符（FR-011）。"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from typing import Any

from fastapi.testclient import TestClient

GROUPS = [f"第{n}組" for n in "一二三四五六"]
STUDENTS = 40


def test_forty_students_across_six_groups(
    client: TestClient,
    auth_header: Callable[[str], dict[str, str]],
    make_token: Callable[[str], str],
    teacher_token: str,
    seed_activity: Callable[..., Any],
) -> None:
    activity = seed_activity(GROUPS)
    expected: Counter[str] = Counter()
    tokens: list[tuple[str, str]] = []
    for index in range(STUDENTS):
        group = GROUPS[index % len(GROUPS)]
        token = make_token("STUDENT")
        response = client.post(
            "/api/join",
            json={"join_code": activity.join_code, "group_name": group, "nickname": f"學生{index}"},
            headers=auth_header(token),
        )
        assert response.status_code == 200
        expected[group] += 1
        tokens.append((token, group))

    def actual() -> dict[str, int]:
        roster = client.get(
            f"/api/teacher/activities/{activity.activity_id}/roster",
            headers=auth_header(teacher_token),
        ).json()
        return {group["name"]: group["online_count"] for group in roster["groups"]}

    assert actual() == dict(expected)
    assert sum(actual().values()) == STUDENTS

    for token, group in tokens[:10]:
        assert client.post("/api/leave", headers=auth_header(token)).status_code == 204
        expected[group] -= 1

    assert actual() == dict(expected)
    assert sum(actual().values()) == STUDENTS - 10
