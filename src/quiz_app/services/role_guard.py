"""角色授權檢查（FR-013、FR-014；憲章原則 IV）。每次請求都由伺服器依 token 判定。"""

from __future__ import annotations

from quiz_app.domain.enums import Role
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.models import Session
from quiz_app.repositories.session_store import SessionStore


class RoleGuard:
    """依分頁 token 取得 Session 並檢查角色。"""

    def __init__(self, session_store: SessionStore) -> None:
        self._session_store = session_store

    def require_session(self, token: str | None) -> Session:
        """沒有 token 或 token 無效時丟出 UNAUTHENTICATED。"""
        session = self._session_store.get(token) if token else None
        if session is None:
            raise DomainError.of(ErrorCode.UNAUTHENTICATED)
        return session

    def require_teacher(self, token: str | None) -> Session:
        """角色不是老師時丟出 FORBIDDEN。"""
        session = self.require_session(token)
        if session.role is not Role.TEACHER:
            raise DomainError.of(ErrorCode.FORBIDDEN)
        return session
