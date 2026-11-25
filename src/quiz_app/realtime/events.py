"""即時事件型別與推播介面（FR-022；research R-03）。

業務服務只依賴 `EventPublisher` 介面發布事件，不直接碰 WebSocket。
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol

from quiz_app.domain.enums import Role
from quiz_app.domain.models import Session


class EventType(StrEnum):
    """伺服器推播的事件類型。"""

    ROSTER_UPDATED = "roster.updated"
    ACTIVITY_STATE_CHANGED = "activity.state_changed"
    ERROR = "error"
    # 子功能 003（contracts/websocket.md）：學生與老師的事件分開，
    # 學生事件一定不含答案（research R-24）
    BUZZ_PROGRESS = "buzz.progress"
    BUZZ_BOARD = "buzz.board"


@dataclass(frozen=True)
class ServerEvent:
    """伺服器事件。"""

    type: EventType
    payload: dict[str, object]

    def to_message(self) -> dict[str, object]:
        """轉成 WebSocket JSON 信封 `{"type", "payload"}`。"""
        return {"type": self.type.value, "payload": self.payload}


@dataclass(frozen=True)
class Audience:
    """推播對象；所有指定的欄位都必須符合（contracts/websocket.md）。"""

    activity_id: str | None = None
    role: Role | None = None
    group_id: str | None = None
    session_token: str | None = None


class EventPublisher(Protocol):
    """推播介面。"""

    def publish(self, event: ServerEvent, audience: Audience) -> None:
        """把事件送給符合 audience 的連線。"""
        ...


MessageHandler = Callable[[Session, dict[str, object]], None]
SnapshotProvider = Callable[[Session], list[ServerEvent]]
