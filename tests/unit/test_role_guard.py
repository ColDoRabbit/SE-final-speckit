"""RoleGuard 單元測試（FR-013、FR-014）。"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from quiz_app.domain.enums import Role
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.repositories.session_store import SessionStore
from quiz_app.services.role_guard import RoleGuard


class _Clock:
    def now(self) -> datetime:
        return datetime(2026, 11, 24, tzinfo=UTC)

    def monotonic(self) -> float:
        return 0.0


@pytest.fixture
def store() -> SessionStore:
    return SessionStore(_Clock())


@pytest.fixture
def guard(store: SessionStore) -> RoleGuard:
    return RoleGuard(store)


@pytest.mark.parametrize("token", [None, "", "not-a-real-token"])
def test_missing_or_invalid_token_is_unauthenticated(guard: RoleGuard, token: str | None) -> None:
    with pytest.raises(DomainError) as excinfo:
        guard.require_session(token)
    assert excinfo.value.code is ErrorCode.UNAUTHENTICATED
    assert excinfo.value.http_status == 401


def test_student_is_forbidden_from_teacher_functions(guard: RoleGuard, store: SessionStore) -> None:
    student = store.create(Role.STUDENT)
    with pytest.raises(DomainError) as excinfo:
        guard.require_teacher(student.token)
    assert excinfo.value.code is ErrorCode.FORBIDDEN
    assert excinfo.value.http_status == 403
    assert excinfo.value.message == "權限不足。"


def test_teacher_passes(guard: RoleGuard, store: SessionStore) -> None:
    teacher = store.create(Role.TEACHER)
    assert guard.require_teacher(teacher.token) == teacher
    assert guard.require_session(teacher.token) == teacher
