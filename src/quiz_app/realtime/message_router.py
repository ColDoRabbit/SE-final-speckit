"""WebSocket 訊息分派（FR-012；research R-03）。

後續子功能以 `register()` 加入新訊息類型（例如 `buzz.submit`），不需修改 WebSocket 端點。
"""

from __future__ import annotations

from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.models import Session
from quiz_app.realtime.events import (
    Audience,
    EventPublisher,
    EventType,
    MessageHandler,
    ServerEvent,
)


class MessageRouter:
    """依訊息 `type` 呼叫已註冊的處理器；無法處理時以 `error` 事件回覆該分頁。"""

    def __init__(self, publisher: EventPublisher) -> None:
        self._publisher = publisher
        self._handlers: dict[str, MessageHandler] = {}

    def register(self, message_type: str, handler: MessageHandler) -> None:
        self._handlers[message_type] = handler

    def dispatch(self, session: Session, message: dict[str, object]) -> None:
        message_type = message.get("type")
        handler = self._handlers.get(message_type) if isinstance(message_type, str) else None
        if handler is None:
            self._reply_error(session, DomainError.of(ErrorCode.UNKNOWN_MESSAGE))
            return
        try:
            handler(session, message)
        except DomainError as error:
            self._reply_error(session, error)

    def _reply_error(self, session: Session, error: DomainError) -> None:
        event = ServerEvent(
            type=EventType.ERROR, payload={"code": error.code.value, "message": error.message}
        )
        self._publisher.publish(event, Audience(session_token=session.token))
