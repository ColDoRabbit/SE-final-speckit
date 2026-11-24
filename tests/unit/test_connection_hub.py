"""ConnectionHub 單元測試（FR-019、FR-022）。"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

from quiz_app.domain.enums import Role
from quiz_app.domain.models import Participant, Session
from quiz_app.realtime.connection_hub import ConnectionHub
from quiz_app.realtime.events import Audience, EventType, ServerEvent
from quiz_app.repositories.participant_registry import ParticipantRegistry

NOW = datetime(2026, 11, 24, tzinfo=UTC)


class FakeWebSocket:
    def __init__(self, fail: bool = False) -> None:
        self.sent: list[dict[str, Any]] = []
        self.fail = fail
        self.attempts = 0

    async def send_json(self, data: dict[str, Any]) -> None:
        self.attempts += 1
        if self.fail:
            raise RuntimeError("connection lost")
        self.sent.append(data)


def _session(token: str, role: Role) -> Session:
    return Session(token=token, role=role, created_at=NOW)


def _join(registry: ParticipantRegistry, token: str, activity_id: str, group_id: str) -> None:
    registry.save(
        Participant(
            session_token=token,
            nickname="n",
            activity_id=activity_id,
            group_id=group_id,
            joined_at=NOW,
            last_seen=0.0,
            left_at=None,
        )
    )


async def _flush() -> None:
    for _ in range(20):
        await asyncio.sleep(0)


def _event(n: int) -> ServerEvent:
    return ServerEvent(type=EventType.ROSTER_UPDATED, payload={"n": n})


def test_filters_by_role_activity_and_session_token() -> None:
    async def scenario() -> None:
        registry = ParticipantRegistry()
        hub = ConnectionHub(registry)
        teacher_ws, s1_ws, s2_ws, s3_ws = (FakeWebSocket() for _ in range(4))
        _join(registry, "s1", "act-1", "g1")
        _join(registry, "s2", "act-1", "g2")
        _join(registry, "s3", "act-2", "g9")
        hub.register(_session("t", Role.TEACHER), teacher_ws)  # type: ignore[arg-type]
        hub.register(_session("s1", Role.STUDENT), s1_ws)  # type: ignore[arg-type]
        hub.register(_session("s2", Role.STUDENT), s2_ws)  # type: ignore[arg-type]
        hub.register(_session("s3", Role.STUDENT), s3_ws)  # type: ignore[arg-type]

        hub.publish(_event(1), Audience(activity_id="act-1", role=Role.TEACHER))
        hub.publish(_event(2), Audience(activity_id="act-1"))
        hub.publish(_event(3), Audience(session_token="s2"))
        hub.publish(_event(4), Audience(activity_id="act-1", group_id="g1"))
        await _flush()

        def numbers(ws: FakeWebSocket) -> list[int]:
            return [message["payload"]["n"] for message in ws.sent]

        # 老師一律符合 activity_id；但 group_id 篩選不適用老師。
        assert numbers(teacher_ws) == [1, 2]
        assert numbers(s1_ws) == [2, 4]
        assert numbers(s2_ws) == [2, 3]
        assert numbers(s3_ws) == []

    asyncio.run(scenario())


def test_events_arrive_in_publish_order() -> None:
    async def scenario() -> None:
        hub = ConnectionHub(ParticipantRegistry())
        ws = FakeWebSocket()
        hub.register(_session("t", Role.TEACHER), ws)  # type: ignore[arg-type]
        for n in range(10):
            hub.publish(_event(n), Audience(role=Role.TEACHER))
        await _flush()
        assert [message["payload"]["n"] for message in ws.sent] == list(range(10))
        assert ws.sent[0] == {"type": "roster.updated", "payload": {"n": 0}}

    asyncio.run(scenario())


def test_failed_connection_is_removed_without_affecting_others() -> None:
    async def scenario() -> None:
        hub = ConnectionHub(ParticipantRegistry())
        broken, healthy = FakeWebSocket(fail=True), FakeWebSocket()
        hub.register(_session("t1", Role.TEACHER), broken)  # type: ignore[arg-type]
        hub.register(_session("t2", Role.TEACHER), healthy)  # type: ignore[arg-type]

        hub.publish(_event(1), Audience(role=Role.TEACHER))
        await _flush()
        hub.publish(_event(2), Audience(role=Role.TEACHER))
        await _flush()

        assert broken.attempts == 1
        assert [message["payload"]["n"] for message in healthy.sent] == [1, 2]
        assert len(hub._connections) == 1

    asyncio.run(scenario())


def test_publish_from_another_thread_is_delivered() -> None:
    """回歸測試：在執行緒池中呼叫 publish（例如同步端點）時事件仍須送達。"""

    async def scenario() -> None:
        hub = ConnectionHub(ParticipantRegistry())
        ws = FakeWebSocket()
        hub.register(_session("t", Role.TEACHER), ws)  # type: ignore[arg-type]
        await asyncio.to_thread(hub.publish, _event(7), Audience(role=Role.TEACHER))
        await _flush()
        assert [message["payload"]["n"] for message in ws.sent] == [7]

    asyncio.run(scenario())


def test_unregister_stops_delivery() -> None:
    async def scenario() -> None:
        hub = ConnectionHub(ParticipantRegistry())
        ws = FakeWebSocket()
        session = _session("t", Role.TEACHER)
        hub.register(session, ws)  # type: ignore[arg-type]
        hub.unregister(session, ws)  # type: ignore[arg-type]
        hub.publish(_event(1), Audience(role=Role.TEACHER))
        await _flush()
        assert ws.sent == []

    asyncio.run(scenario())
