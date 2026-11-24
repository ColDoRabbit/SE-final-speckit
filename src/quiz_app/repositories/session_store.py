"""分頁身分儲存（FR-019）。僅存在記憶體，伺服器重新啟動後清空。"""

from __future__ import annotations

import secrets

from quiz_app.domain.enums import Role
from quiz_app.domain.models import Session
from quiz_app.infra.clock import Clock


class SessionStore:
    """以 token 為鍵保存 Session；token 不得寫入 log（憲章原則 II）。"""

    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._sessions: dict[str, Session] = {}

    def create(self, role: Role) -> Session:
        """建立新的分頁身分。"""
        session = Session(token=secrets.token_urlsafe(32), role=role, created_at=self._clock.now())
        self._sessions[session.token] = session
        return session

    def get(self, token: str) -> Session | None:
        """找不到時回傳 None。"""
        return self._sessions.get(token)
