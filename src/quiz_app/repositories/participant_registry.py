"""學生參與者與在線狀態（FR-009）。僅存在記憶體，伺服器重新啟動後清空。"""

from __future__ import annotations

from quiz_app.domain.models import Participant


class ParticipantRegistry:
    """以分頁 token 為鍵保存參與者；一個 token 最多一筆。"""

    def __init__(self) -> None:
        self._participants: dict[str, Participant] = {}

    def find_by_session(self, token: str) -> Participant | None:
        return self._participants.get(token)

    def save(self, participant: Participant) -> None:
        self._participants[participant.session_token] = participant

    def list_by_activity(self, activity_id: str) -> list[Participant]:
        return [p for p in self._participants.values() if p.activity_id == activity_id]
