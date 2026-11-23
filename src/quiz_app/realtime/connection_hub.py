"""WebSocket 連線管理與推播（FR-019、FR-022；contracts/websocket.md）。"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field

from starlette.websockets import WebSocket

from quiz_app.domain.enums import Role
from quiz_app.domain.models import Session
from quiz_app.realtime.events import Audience, ServerEvent
from quiz_app.repositories.participant_registry import ParticipantRegistry

logger = logging.getLogger(__name__)


@dataclass
class _Connection:
    session: Session
    websocket: WebSocket
    queue: asyncio.Queue[dict[str, object]] = field(default_factory=asyncio.Queue)
    sender: asyncio.Task[None] | None = None


class ConnectionHub:
    """實作 `EventPublisher`：依 Audience 篩選連線，每條連線依發布順序送出。"""

    def __init__(self, participant_registry: ParticipantRegistry) -> None:
        self._participant_registry = participant_registry
        self._connections: dict[int, _Connection] = {}

    def register(self, session: Session, websocket: WebSocket) -> None:
        """註冊連線並啟動其傳送 task（必須在事件迴圈中呼叫）。"""
        connection = _Connection(session=session, websocket=websocket)
        connection.sender = asyncio.get_running_loop().create_task(self._send_loop(connection))
        self._connections[id(websocket)] = connection

    def unregister(self, session: Session, websocket: WebSocket) -> None:
        """移除連線並停止其傳送 task；連線不存在時不動作。"""
        connection = self._connections.pop(id(websocket), None)
        if connection is not None and connection.sender is not None:
            connection.sender.cancel()

    def publish(self, event: ServerEvent, audience: Audience) -> None:
        """同步方法：把事件放進每條符合條件連線的佇列。"""
        message = event.to_message()
        for connection in list(self._connections.values()):
            if self._matches(connection.session, audience):
                connection.queue.put_nowait(message)

    def _matches(self, session: Session, audience: Audience) -> bool:
        if audience.session_token is not None and session.token != audience.session_token:
            return False
        if audience.role is not None and session.role is not audience.role:
            return False
        if audience.activity_id is None and audience.group_id is None:
            return True
        if session.role is Role.TEACHER:
            # 同一時間只有一場活動：老師一律符合 activity_id；組別篩選不適用老師。
            return audience.group_id is None
        participant = self._participant_registry.find_by_session(session.token)
        if participant is None:
            return False
        if audience.activity_id is not None and participant.activity_id != audience.activity_id:
            return False
        return audience.group_id is None or participant.group_id == audience.group_id

    async def _send_loop(self, connection: _Connection) -> None:
        while True:
            message = await connection.queue.get()
            try:
                await connection.websocket.send_json(message)
            except Exception:
                # 傳送失敗代表連線已失效：移除它，不影響其他連線（不記錄 token，憲章原則 II）。
                logger.info("WebSocket 傳送失敗，已移除連線（角色：%s）", connection.session.role)
                self._connections.pop(id(connection.websocket), None)
                return
