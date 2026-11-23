"""AuthService 單元測試（FR-001、FR-002；AC-008）。"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from quiz_app.domain.enums import Role
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.infra.settings import Settings
from quiz_app.repositories.session_store import SessionStore
from quiz_app.services.auth_service import AuthService


class _Clock:
    def now(self) -> datetime:
        return datetime(2026, 11, 24, tzinfo=UTC)

    def monotonic(self) -> float:
        return 0.0


def _service(passcode: str | None) -> tuple[AuthService, SessionStore]:
    store = SessionStore(_Clock())
    settings = Settings(_env_file=None, teacher_passcode=passcode)  # type: ignore[call-arg]
    return AuthService(settings, store), store


def test_correct_passcode_creates_teacher_session() -> None:
    service, store = _service("test-pass")
    session = service.enter_as_teacher("test-pass")
    assert session.role is Role.TEACHER
    assert store.get(session.token) == session


def test_ac_008_wrong_passcode_is_rejected() -> None:
    service, _ = _service("test-pass")
    with pytest.raises(DomainError) as excinfo:
        service.enter_as_teacher("wrong")
    assert excinfo.value.code is ErrorCode.WRONG_PASSCODE
    assert excinfo.value.http_status == 401


def test_enter_as_student_returns_distinct_student_sessions() -> None:
    service, store = _service(None)  # 學生進入不需要通行碼
    first = service.enter_as_student()
    second = service.enter_as_student()
    assert first.role is Role.STUDENT and second.role is Role.STUDENT
    assert first.token != second.token
    assert store.get(first.token) == first


@pytest.mark.parametrize("configured", [None, ""])
def test_unconfigured_passcode_is_reported(configured: str | None) -> None:
    service, _ = _service(configured)
    with pytest.raises(DomainError) as excinfo:
        service.enter_as_teacher("anything")
    assert excinfo.value.code is ErrorCode.PASSCODE_NOT_CONFIGURED
    assert excinfo.value.http_status == 503
