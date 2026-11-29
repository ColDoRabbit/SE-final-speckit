"""US1：老師確認後寫回已記錄位置，未搶答不寫，重複匯出覆寫（AC-001～003、009）。"""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient
from support.buzz_helpers import bearer
from support.export_helpers import prepare_export_scenario


def _export(client: TestClient, token: str) -> Any:
    return client.post("/api/teacher/buzz/results/export", headers=bearer(token))


def test_004_ac_001_single_answer_uses_imported_position(
    client: TestClient, container: Any, clock: Any, fake_gateway: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)

    response = _export(client, scenario.teacher.token)

    assert response.status_code == 200
    assert ("AB6", "CPU") in [
        (write.cell.to_a1(), write.text) for write in fake_gateway.writes[0][1]
    ]


def test_004_ac_002_group_answers_use_each_recorded_position(
    client: TestClient, container: Any, clock: Any, fake_gateway: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)

    _export(client, scenario.teacher.token)

    writes = [(write.cell.to_a1(), write.text) for write in fake_gateway.writes[0][1]]
    assert writes[1:] == [("AB10", "CPU"), ("AB11", "作業系統")]


def test_004_writes_only_the_winning_answers(
    client: TestClient, container: Any, clock: Any, fake_gateway: Any
) -> None:
    """003 AC-031（2026-11-29）：同一題有其他組的作答時，只寫回搶答成功的答案。"""
    scenario = prepare_export_scenario(container, clock, with_late_submissions=True)

    response = _export(client, scenario.teacher.token)

    assert response.status_code == 200
    writes = [(write.cell.to_a1(), write.text) for write in fake_gateway.writes[0][1]]
    assert writes == [("AB6", "CPU"), ("AB10", "CPU"), ("AB11", "作業系統")]
    assert "LATE-MARKER" not in str(writes)
    assert response.json()["summary"]["written_cell_count"] == 3


def test_004_ac_003_unanswered_question_sends_no_write(
    client: TestClient, container: Any, clock: Any, fake_gateway: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)

    response = _export(client, scenario.teacher.token)

    assert response.json()["summary"]["written_question_count"] == 2
    assert response.json()["summary"]["written_cell_count"] == 3
    assert "AB15" not in {write.cell.to_a1() for write in fake_gateway.writes[0][1]}


def test_004_ac_003_all_unanswered_succeeds_without_google_request(
    client: TestClient, container: Any, clock: Any, fake_gateway: Any
) -> None:
    scenario = prepare_export_scenario(container, clock, with_winners=False)

    response = _export(client, scenario.teacher.token)

    assert response.status_code == 200
    assert response.json()["summary"]["written_question_count"] == 0
    assert response.json()["summary"]["written_cell_count"] == 0
    assert fake_gateway.write_count == 0


def test_004_ac_009_three_exports_overwrite_the_same_positions(
    client: TestClient, container: Any, clock: Any, fake_gateway: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)

    responses = [_export(client, scenario.teacher.token) for _ in range(3)]

    assert [response.status_code for response in responses] == [200, 200, 200]
    assert fake_gateway.write_count == 3
    first = fake_gateway.writes[0]
    assert fake_gateway.writes == [first, first, first]
