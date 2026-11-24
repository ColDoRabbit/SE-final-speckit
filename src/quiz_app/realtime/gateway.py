"""WebSocket 端點 /ws（FR-019；contracts/websocket.md）。"""

from __future__ import annotations

import asyncio
import json

from starlette.websockets import WebSocket, WebSocketDisconnect

from quiz_app.domain.models import Session
from quiz_app.realtime.connection_hub import ConnectionHub
from quiz_app.realtime.events import Audience, SnapshotProvider
from quiz_app.realtime.message_router import MessageRouter
from quiz_app.repositories.session_store import SessionStore

CLOSE_AUTH_FAILED = 4401
CLOSE_MALFORMED = 4400


class RealtimeGateway:
    """驗證 auth、註冊連線、送出初始快照，並把後續訊息交給 MessageRouter。

    WebSocket 斷線只移除連線，不改變在線狀態（research R-04）。
    """

    def __init__(
        self,
        session_store: SessionStore,
        hub: ConnectionHub,
        router: MessageRouter,
        auth_timeout_seconds: float = 5,
    ) -> None:
        self.auth_timeout_seconds = auth_timeout_seconds
        self._session_store = session_store
        self._hub = hub
        self._router = router
        self._snapshot_providers: list[SnapshotProvider] = []

    def add_snapshot_provider(self, provider: SnapshotProvider) -> None:
        """註冊在 auth 成功後依序呼叫的初始快照來源。"""
        self._snapshot_providers.append(provider)

    async def handle(self, websocket: WebSocket) -> None:
        await websocket.accept()
        session = await self._authenticate(websocket)
        if session is None:
            return
        self._hub.register(session, websocket)
        try:
            for provider in self._snapshot_providers:
                for event in provider(session):
                    self._hub.publish(event, Audience(session_token=session.token))
            while True:
                message = await self._receive_envelope(websocket)
                if message is None:
                    await websocket.close(code=CLOSE_MALFORMED)
                    return
                self._router.dispatch(session, message)
        except WebSocketDisconnect:
            return
        finally:
            self._hub.unregister(session, websocket)

    async def _authenticate(self, websocket: WebSocket) -> Session | None:
        """第一則訊息必須是 auth；逾時、無效 token 以 4401 關閉，格式錯誤以 4400 關閉。"""
        try:
            message = await asyncio.wait_for(
                self._receive_envelope(websocket), timeout=self.auth_timeout_seconds
            )
        except TimeoutError:
            await websocket.close(code=CLOSE_AUTH_FAILED)
            return None
        except WebSocketDisconnect:
            return None
        if message is None:
            await websocket.close(code=CLOSE_MALFORMED)
            return None
        payload = message.get("payload")
        token = payload.get("token") if isinstance(payload, dict) else None
        session = (
            self._session_store.get(token)
            if message.get("type") == "auth" and isinstance(token, str)
            else None
        )
        if session is None:
            await websocket.close(code=CLOSE_AUTH_FAILED)
            return None
        await websocket.send_json({"type": "auth.ok", "payload": {"role": session.role.value}})
        return session

    @staticmethod
    async def _receive_envelope(websocket: WebSocket) -> dict[str, object] | None:
        """接收一則訊息；不是 `{"type": str, "payload"?: dict}` 的 JSON 時回傳 None。"""
        received = await websocket.receive()
        if received["type"] == "websocket.disconnect":
            raise WebSocketDisconnect(code=int(received.get("code", 1000)))
        text = received.get("text")
        if not isinstance(text, str):
            return None
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return None
        if not isinstance(data, dict) or not isinstance(data.get("type"), str):
            return None
        if "payload" in data and not isinstance(data["payload"], dict):
            return None
        return data
