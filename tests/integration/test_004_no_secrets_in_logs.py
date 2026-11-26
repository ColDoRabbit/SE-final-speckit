"""004 錯誤不得洩漏 token、金鑰片段、Google body 或內部物件。"""

from __future__ import annotations

import logging
from typing import Any

from fastapi.testclient import TestClient
from support.buzz_helpers import bearer
from support.export_helpers import prepare_export_scenario

from quiz_app.domain.buzz import BuzzQuestion
from quiz_app.domain.errors import ErrorCode

MARKERS = (
    "teacher-secret-token",
    "PRIVATE_KEY_MARKER",
    '{"error":{"message":"raw google body"}}',
    "Submission(",
)


def _assert_hidden(response: Any, caplog: Any) -> None:
    for marker in MARKERS:
        assert marker not in response.text
        assert marker not in caplog.text


def test_004_permission_and_network_failures_do_not_leak_sensitive_data(
    client: TestClient, container: Any, clock: Any, fake_gateway: Any, caplog: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)
    with caplog.at_level(logging.DEBUG):
        fake_gateway.write_fail_with = ErrorCode.SHEET_WRITE_DENIED
        permission = client.post(
            "/api/teacher/buzz/results/export", headers=bearer(scenario.teacher.token)
        )
        fake_gateway.write_fail_with = ErrorCode.SHEET_WRITE_UNAVAILABLE
        unavailable = client.post(
            "/api/teacher/buzz/results/export", headers=bearer(scenario.teacher.token)
        )

    assert permission.status_code == 422
    assert unavailable.status_code == 502
    _assert_hidden(permission, caplog)
    _assert_hidden(unavailable, caplog)


def test_004_mismatch_does_not_log_internal_objects(
    client: TestClient, container: Any, clock: Any, fake_gateway: Any, caplog: Any
) -> None:
    scenario = prepare_export_scenario(container, clock)
    scenario.board.questions[0] = BuzzQuestion(9, scenario.board.questions[0].kind, [None])
    with caplog.at_level(logging.DEBUG):
        response = client.post(
            "/api/teacher/buzz/results/export", headers=bearer(scenario.teacher.token)
        )

    assert response.status_code == 409
    assert fake_gateway.write_count == 0
    _assert_hidden(response, caplog)
