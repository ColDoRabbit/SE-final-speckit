"""角色進入（FR-001、FR-002；AC-008）。

通行碼只從本機設定讀取並以固定時間比對；通行碼與 token 都不寫入 log（憲章原則 II）。
"""

from __future__ import annotations

import secrets

from quiz_app.domain.enums import Role
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.models import Session
from quiz_app.infra.settings import Settings
from quiz_app.repositories.session_store import SessionStore


class AuthService:
    """驗證老師通行碼並建立分頁身分。"""

    def __init__(self, settings: Settings, session_store: SessionStore) -> None:
        self._settings = settings
        self._session_store = session_store

    def enter_as_teacher(self, passcode: str) -> Session:
        """通行碼未設定時丟出 PASSCODE_NOT_CONFIGURED；不符時丟出 WRONG_PASSCODE。"""
        expected = self._settings.teacher_passcode
        if not expected:
            raise DomainError.of(ErrorCode.PASSCODE_NOT_CONFIGURED)
        if not secrets.compare_digest(passcode.encode("utf-8"), expected.encode("utf-8")):
            raise DomainError.of(ErrorCode.WRONG_PASSCODE)
        return self._session_store.create(Role.TEACHER)

    def enter_as_student(self) -> Session:
        """學生不需通行碼；每次呼叫都是新的分頁身分（FR-019）。"""
        return self._session_store.create(Role.STUDENT)
