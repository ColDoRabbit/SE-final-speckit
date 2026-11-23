"""MessageRouter 單元測試（FR-012；research R-03）。"""

from __future__ import annotations

from datetime import UTC, datetime

from quiz_app.domain.enums import Role
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.models import Session
from quiz_app.realtime.events import Audience, ServerEvent
from quiz_app.realtime.message_router import MessageRouter

SESSION = Session(token="tok", role=Role.STUDENT, created_at=datetime(2026, 11, 24, tzinfo=UTC))


class FakePublisher:
    def __init__(self) -> None:
        self.published: list[tuple[ServerEvent, Audience]] = []

    def publish(self, event: ServerEvent, audience: Audience) -> None:
        self.published.append((event, audience))


def test_registered_handler_receives_session_and_message() -> None:
    publisher = FakePublisher()
    router = MessageRouter(publisher)
    calls: list[tuple[Session, dict[str, object]]] = []
    router.register("heartbeat", lambda session, message: calls.append((session, message)))

    router.dispatch(SESSION, {"type": "heartbeat", "payload": {}})

    assert calls == [(SESSION, {"type": "heartbeat", "payload": {}})]
    assert publisher.published == []


def test_unknown_type_replies_error_to_that_session_only() -> None:
    publisher = FakePublisher()
    router = MessageRouter(publisher)

    router.dispatch(SESSION, {"type": "buzz.submit", "payload": {}})

    assert len(publisher.published) == 1
    event, audience = publisher.published[0]
    assert event.to_message() == {
        "type": "error",
        "payload": {"code": "UNKNOWN_MESSAGE", "message": "無法辨識的訊息類型。"},
    }
    assert audience == Audience(session_token="tok")


def test_domain_error_from_handler_is_reported_not_swallowed() -> None:
    publisher = FakePublisher()
    router = MessageRouter(publisher)

    def failing_handler(session: Session, message: dict[str, object]) -> None:
        raise DomainError.of(ErrorCode.ACTIVITY_ENDED)

    router.register("heartbeat", failing_handler)
    router.dispatch(SESSION, {"type": "heartbeat"})

    event, _ = publisher.published[0]
    assert event.payload["code"] == "ACTIVITY_ENDED"
    assert event.payload["message"] == "活動已結束，無法加入。"
