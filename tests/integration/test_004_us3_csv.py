"""US3：老師下載 UTF-8 CSV，學生與錯誤階段不得下載（AC-006、AC-007、FR-010）。"""

from __future__ import annotations

import csv
import io
from typing import Any

from fastapi.testclient import TestClient
from support.buzz_helpers import bearer
from support.export_helpers import prepare_export_scenario

from quiz_app.domain.enums import ActivityStatus

PATH = "/api/teacher/buzz/results.csv"


def test_004_ac_007_teacher_download_has_bom_headers_and_parseable_rows(
    client: TestClient, container: Any, clock: Any, fake_gateway: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)

    response = client.get(PATH, headers=bearer(scenario.teacher.token))

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert response.headers["content-disposition"] == (
        f'attachment; filename="buzz-results-{scenario.activity.join_code}.csv"'
    )
    assert response.headers["cache-control"] == "no-store"
    assert response.content.startswith(b"\xef\xbb\xbf")
    rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"), newline="")))
    assert rows == [
        ["題號", "搶答成功組別", "答案"],
        ["1", "第一組", "CPU"],
        ["2", "第一組", "（1）CPU；（2）作業系統"],
        ["3", "", ""],
    ]
    assert fake_gateway.write_count == 0


def test_004_csv_contains_only_the_winning_answers(
    client: TestClient, container: Any, clock: Any
) -> None:
    """003 AC-031（2026-11-29）：CSV 每題只有搶答成功的組別與答案。"""
    scenario = prepare_export_scenario(container, clock, with_late_submissions=True)

    response = client.get(PATH, headers=bearer(scenario.teacher.token))

    assert response.status_code == 200
    rows = list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"), newline="")))
    assert rows[1:] == [
        ["1", "第一組", "CPU"],
        ["2", "第一組", "（1）CPU；（2）作業系統"],
        ["3", "", ""],
    ]
    assert "LATE-MARKER" not in response.text
    assert "第二組" not in response.text


def test_004_ac_006_student_cannot_download_csv(
    client: TestClient, container: Any, clock: Any, student_token: str
) -> None:
    prepare_export_scenario(container, clock)
    response = client.get(PATH, headers=bearer(student_token))
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "FORBIDDEN"
    assert "CPU" not in response.text


def test_004_fr_010_in_progress_activity_cannot_download_csv(
    client: TestClient, container: Any, clock: Any
) -> None:
    scenario = prepare_export_scenario(container, clock, status=ActivityStatus.IN_PROGRESS)
    response = client.get(PATH, headers=bearer(scenario.teacher.token))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "RESULTS_NOT_AVAILABLE"
