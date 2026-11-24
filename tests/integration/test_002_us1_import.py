"""US-01 整合測試：老師以試算表網址匯入題目（FR-001 ~ FR-014、FR-016）。

每條 AC 一個 `test_002_ac_###_…`。以假的 GuidedNotesGateway 提供學習單，不連線 Google。
「題目不變」以 QuestionRepository 驗證（查看清單的 API 屬於 US-02）。
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import pytest
from conftest import SHEET_URL, FakeClock
from fastapi.testclient import TestClient
from support.fake_guided_notes_gateway import DEFAULT_EMAIL, FakeGuidedNotesGateway
from support.guided_notes_builder import BuiltSheet, build_guided_notes, group, single

from quiz_app.domain.errors import ErrorCode
from quiz_app.domain.questions import SheetGrid

TEMPLATE = [group(1, 2), group(2, 2), single(3), single(4)]


def _use(gateway: FakeGuidedNotesGateway, questions: list[Any], **options: Any) -> BuiltSheet:
    sheet = build_guided_notes(questions, **options)
    gateway.use_grid(sheet.grid)
    return sheet


def _questions(response: Any) -> list[tuple[int, str, int]]:
    body = response.json()["question_set"]
    return [(q["number"], q["kind"], q["blank_count"]) for q in body["questions"]]


def _stored_numbers(container: Any, activity_id: str) -> list[int] | None:
    stored = container.question_repository.find_by_activity(activity_id)
    return None if stored is None else [q.number for q in stored.questions]


def _code(response: Any) -> str:
    return str(response.json()["error"]["code"])


@pytest.fixture
def activity(seed_activity: Callable[..., Any]) -> Any:
    return seed_activity(["第一組", "第二組"])


# ---------- 正常案例 ----------


def test_002_ac_001_six_singles(activity: Any, teacher_token: str, import_questions: Any) -> None:
    response = import_questions(teacher_token)
    assert response.status_code == 200
    assert _questions(response) == [(n, "SINGLE", 1) for n in range(1, 7)]
    assert response.json()["question_set"]["total"] == 6


def test_002_ac_002_groups_and_singles(
    activity: Any, teacher_token: str, import_questions: Any, fake_gateway: Any
) -> None:
    _use(fake_gateway, TEMPLATE)
    assert _questions(import_questions(teacher_token)) == [
        (1, "GROUP", 2),
        (2, "GROUP", 2),
        (3, "SINGLE", 1),
        (4, "SINGLE", 1),
    ]


def test_002_ac_003_shifted_table_same_result(
    activity: Any, teacher_token: str, import_questions: Any, fake_gateway: Any
) -> None:
    _use(fake_gateway, TEMPLATE)
    original = _questions(import_questions(teacher_token))
    _use(fake_gateway, TEMPLATE, shift_rows=5, shift_columns=2)
    assert _questions(import_questions(teacher_token)) == original


def test_002_ac_009_reordered_columns_same_result(
    activity: Any, teacher_token: str, import_questions: Any, fake_gateway: Any
) -> None:
    _use(fake_gateway, TEMPLATE)
    original = _questions(import_questions(teacher_token))
    _use(
        fake_gateway,
        TEMPLATE,
        column_order=("題號", "作答", "題目"),
        extra_columns=[(1, "備註")],
        extra_blank_rows=2,
    )
    assert _questions(import_questions(teacher_token)) == original


def test_002_ac_008_reimport_replaces(
    activity: Any, teacher_token: str, import_questions: Any, fake_gateway: Any, container: Any
) -> None:
    import_questions(teacher_token)
    _use(fake_gateway, [single(n) for n in range(1, 5)])
    response = import_questions(teacher_token)
    assert response.status_code == 200
    assert _stored_numbers(container, activity.activity_id) == [1, 2, 3, 4]


def test_002_ac_016_view_only_succeeds_with_reminder_data(
    activity: Any, teacher_token: str, import_questions: Any, fake_gateway: Any
) -> None:
    fake_gateway.writable = False
    body = import_questions(teacher_token).json()["question_set"]
    assert body["writable"] is False
    assert body["service_account_email"] == DEFAULT_EMAIL


def test_002_ac_021_half_width_labels(
    activity: Any, teacher_token: str, import_questions: Any, fake_gateway: Any
) -> None:
    _use(fake_gateway, [group(1, 2, half_width=True)])
    assert _questions(import_questions(teacher_token)) == [(1, "GROUP", 2)]


def test_002_ac_028_gap_in_numbers(
    activity: Any, teacher_token: str, import_questions: Any, fake_gateway: Any
) -> None:
    _use(fake_gateway, [single(n) for n in (1, 2, 4, 5)])
    response = import_questions(teacher_token)
    assert response.status_code == 200
    assert [q[0] for q in _questions(response)] == [1, 2, 4, 5]
    assert response.json()["question_set"]["missing_numbers"] == [3]


def _two_worksheets(fake_gateway: Any) -> None:
    six = build_guided_notes([single(n) for n in range(1, 7)]).grid
    four = build_guided_notes([single(n) for n in range(1, 5)]).grid
    fake_gateway.worksheets = [(0, "第一章", six), (987, "第二章", four)]


def test_002_ac_029_reads_worksheet_in_url(
    activity: Any, teacher_token: str, import_questions: Any, fake_gateway: Any
) -> None:
    _two_worksheets(fake_gateway)
    body = import_questions(teacher_token, f"{SHEET_URL}#gid=987").json()["question_set"]
    assert body["total"] == 4
    assert body["source"]["worksheet_title"] == "第二章"


def test_002_ac_030_without_gid_reads_first_worksheet(
    activity: Any, teacher_token: str, import_questions: Any, fake_gateway: Any
) -> None:
    _two_worksheets(fake_gateway)
    body = import_questions(teacher_token).json()["question_set"]
    assert body["total"] == 6
    assert body["source"]["worksheet_title"] == "第一章"


# ---------- 錯誤情境：原題目不變 ----------


@pytest.fixture
def imported(activity: Any, teacher_token: str, import_questions: Any, container: Any) -> Any:
    """先匯入 6 題，作為「目前的題目」。"""
    assert import_questions(teacher_token).status_code == 200
    assert _stored_numbers(container, activity.activity_id) == [1, 2, 3, 4, 5, 6]
    return activity


def _assert_unchanged(container: Any, activity: Any) -> None:
    assert _stored_numbers(container, activity.activity_id) == [1, 2, 3, 4, 5, 6]


def test_002_ac_004_invalid_url(
    imported: Any, teacher_token: str, import_questions: Any, container: Any
) -> None:
    response = import_questions(teacher_token, "https://example.com/sheet")
    assert response.status_code == 422
    assert _code(response) == "INVALID_SHEET_URL"
    _assert_unchanged(container, imported)


def test_002_ac_004_no_permission(
    imported: Any, teacher_token: str, import_questions: Any, fake_gateway: Any, container: Any
) -> None:
    fake_gateway.fail_with = ErrorCode.SHEET_ACCESS_DENIED
    response = import_questions(teacher_token)
    assert response.status_code == 422
    assert _code(response) == "SHEET_ACCESS_DENIED"
    assert DEFAULT_EMAIL in response.json()["error"]["details"][0]["message"]
    _assert_unchanged(container, imported)


def test_002_ac_005_header_not_found(
    imported: Any, teacher_token: str, import_questions: Any, fake_gateway: Any, container: Any
) -> None:
    _use(fake_gateway, [single(1)], header_titles=("題號", "題目", "答案"))
    response = import_questions(teacher_token)
    assert response.status_code == 422
    assert _code(response) == "HEADER_NOT_FOUND"
    assert response.json()["error"]["details"][0]["message"] == "找不到「作答」。"
    _assert_unchanged(container, imported)


def test_002_ac_010_no_questions(
    imported: Any, teacher_token: str, import_questions: Any, fake_gateway: Any, container: Any
) -> None:
    _use(fake_gateway, [])
    response = import_questions(teacher_token)
    assert response.status_code == 422
    assert _code(response) == "NO_QUESTIONS"
    _assert_unchanged(container, imported)


def test_002_ac_011_format_error_keeps_questions(
    imported: Any, teacher_token: str, import_questions: Any, fake_gateway: Any, container: Any
) -> None:
    fake_gateway.use_grid(SheetGrid([["只有說明文字，沒有標題列"]], [], 5))
    response = import_questions(teacher_token)
    assert _code(response) == "HEADER_NOT_FOUND"
    _assert_unchanged(container, imported)


def test_002_ac_020_invalid_blank_labels(
    imported: Any, teacher_token: str, import_questions: Any, fake_gateway: Any, container: Any
) -> None:
    from support.guided_notes_builder import group_with_labels

    _use(fake_gateway, [single(1), group_with_labels(2, ["（1）", "（3）"])])
    response = import_questions(teacher_token)
    assert response.status_code == 422
    assert _code(response) == "INVALID_BLANK_LABELS"
    assert response.json()["error"]["details"][0]["message"].startswith("題號 2：")
    _assert_unchanged(container, imported)


def test_002_ac_027_duplicate_numbers(
    imported: Any, teacher_token: str, import_questions: Any, fake_gateway: Any, container: Any
) -> None:
    _use(fake_gateway, [single(1), single(3), single(3)])
    response = import_questions(teacher_token)
    assert response.status_code == 422
    assert _code(response) == "DUPLICATE_QUESTION_NUMBER"
    assert response.json()["error"]["details"][0]["message"].startswith("題號 3：")
    _assert_unchanged(container, imported)


def test_002_ac_031_worksheet_not_found(
    imported: Any, teacher_token: str, import_questions: Any, container: Any
) -> None:
    response = import_questions(teacher_token, f"{SHEET_URL}#gid=55")
    assert response.status_code == 422
    assert _code(response) == "WORKSHEET_NOT_FOUND"
    _assert_unchanged(container, imported)


def test_002_ac_023_activity_ended_during_fetch(
    imported: Any, teacher_token: str, import_questions: Any, fake_gateway: Any, container: Any
) -> None:
    fake_gateway.on_fetch = imported.end
    _use(fake_gateway, [single(n) for n in range(1, 4)])
    response = import_questions(teacher_token)
    assert response.status_code == 409
    assert _code(response) == "ACTIVITY_CHANGED"
    _assert_unchanged(container, imported)


# ---------- 活動狀態與權限 ----------


def test_002_ac_006_in_progress_rejected(
    seed_activity: Callable[..., Any], teacher_token: str, import_questions: Any, fake_gateway: Any
) -> None:
    seed_activity(["第一組", "第二組"], status="IN_PROGRESS")
    response = import_questions(teacher_token)
    assert response.status_code == 409
    assert _code(response) == "ACTIVITY_NOT_PREPARING"
    assert fake_gateway.fetch_count == 0


def test_002_ac_015_no_activity(
    teacher_token: str, import_questions: Any, fake_gateway: Any
) -> None:
    response = import_questions(teacher_token)
    assert response.status_code == 409
    assert _code(response) == "NO_CURRENT_ACTIVITY"
    assert response.json()["error"]["message"] == "請先建立活動。"
    assert fake_gateway.fetch_count == 0


def test_002_ac_007_student_is_rejected(
    activity: Any, student_token: str, import_questions: Any, fake_gateway: Any
) -> None:
    response = import_questions(student_token)
    assert response.status_code == 403
    assert _code(response) == "FORBIDDEN"
    assert "question_set" not in response.json()
    assert fake_gateway.fetch_count == 0


def test_002_ac_007_missing_token_is_rejected(activity: Any, client: TestClient) -> None:
    response = client.post("/api/teacher/questions/import", json={"sheet_url": SHEET_URL})
    assert response.status_code == 401
    assert _code(response) == "UNAUTHENTICATED"


def test_002_ac_018_new_activity_has_no_questions(
    imported: Any,
    teacher_token: str,
    client: TestClient,
    auth_header: Callable[[str], dict[str, str]],
    container: Any,
) -> None:
    response = client.post(
        "/api/teacher/activities",
        json={"group_names": ["甲", "乙"], "confirm_end_current": True},
        headers=auth_header(teacher_token),
    )
    assert response.status_code == 201
    new_id = response.json()["activity"]["activity_id"]
    assert new_id != imported.activity_id
    assert container.question_repository.find_by_activity(new_id) is None


def test_002_ac_017_google_not_configured(
    settings: Any,
    clock: FakeClock,
    caplog: pytest.LogCaptureFixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """未注入 gateway：使用真實 GoogleSheetsGateway，未設定金鑰時回 503，且沒有任何對外連線。"""
    import requests

    from quiz_app.domain.enums import ActivityStatus, Role
    from quiz_app.domain.models import Activity
    from quiz_app.main import create_app

    def no_network(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("不得連線到外部服務")

    monkeypatch.setattr(requests.Session, "request", no_network)
    with caplog.at_level(logging.WARNING):
        app = create_app(settings, clock)
    assert (
        "未設定 Google 服務帳戶金鑰（GOOGLE_SERVICE_ACCOUNT_FILE），匯入題目功能停用" in caplog.text
    )

    container = app.state.container
    container.activity_repository.save_activity(
        Activity("act", "123456", ActivityStatus.PREPARING, 1, clock.now(), [])
    )
    token = container.session_store.create(Role.TEACHER).token
    with TestClient(app) as client:
        response = client.post(
            "/api/teacher/questions/import",
            json={"sheet_url": SHEET_URL},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert response.status_code == 503
    assert _code(response) == "GOOGLE_NOT_CONFIGURED"
    assert response.json()["error"]["details"] == []
