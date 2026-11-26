"""004 老師匯出 API 契約（contracts/http-api.md）。"""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient
from support.buzz_helpers import bearer
from support.export_helpers import prepare_export_scenario

SUMMARY_KEYS = {
    "activity_id",
    "spreadsheet_title",
    "worksheet_title",
    "written_question_count",
    "written_cell_count",
}


def test_004_ac_001_sheet_export_response_matches_contract(
    client: TestClient, container: Any, clock: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)

    response = client.post(
        "/api/teacher/buzz/results/export", headers=bearer(scenario.teacher.token)
    )

    assert response.status_code == 200
    assert set(response.json()) == {"summary"}
    summary = response.json()["summary"]
    assert set(summary) == SUMMARY_KEYS
    assert summary == {
        "activity_id": scenario.activity.activity_id,
        "spreadsheet_title": "作業系統 Guided Notes",
        "worksheet_title": "學習單",
        "written_question_count": 2,
        "written_cell_count": 3,
    }
    serialized = response.text.lower()
    for forbidden in ("spreadsheet_id", "https://", "ab6", "cpu", "answers"):
        assert forbidden not in serialized

