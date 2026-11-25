"""領域模型（data-model.md；diagrams/001-class.puml 的 domain 套件）。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.errors import DomainError, ErrorCode, ValidationError

_PHASE_LABELS = {
    ActivityStatus.PREPARING: "準備中",
    ActivityStatus.IN_PROGRESS: "進行中",
    ActivityStatus.ENDED: "已結束",
}


def current_phase_detail(status: ActivityStatus) -> ValidationError:
    """說明活動目前階段的錯誤細節，例如「目前階段：進行中」（003 FR-001、AC-009）。"""
    return ValidationError(field="status", message=f"目前階段：{_PHASE_LABELS[status]}")


@dataclass
class Session:
    """一個瀏覽器分頁的身分（FR-019）。"""

    token: str
    role: Role
    created_at: datetime


@dataclass
class Group:
    """活動中的參與組別。"""

    group_id: str
    name: str


@dataclass
class Activity:
    """一場搶答活動。"""

    activity_id: str
    join_code: str
    status: ActivityStatus
    version: int
    created_at: datetime
    groups: list[Group] = field(default_factory=list)
    started_at: datetime | None = None  # 開始搶答的伺服器時間（子功能 003）

    def find_group_by_name(self, name: str) -> Group | None:
        """去除前後空白並不分大小寫比對組別名稱（FR-007，比對規則同 FR-005）。"""
        target = name.strip().casefold()
        for group in self.groups:
            if group.name.strip().casefold() == target:
                return group
        return None

    def is_joinable(self) -> bool:
        """準備中或進行中的活動可加入（FR-015）。"""
        return self.status in (ActivityStatus.PREPARING, ActivityStatus.IN_PROGRESS)

    def is_group_locked(self) -> bool:
        """進行中的活動禁止換組（FR-017）。"""
        return self.status == ActivityStatus.IN_PROGRESS

    def end(self) -> None:
        """結束活動並遞增版本；已結束時不動作（FR-003）。"""
        if self.status == ActivityStatus.ENDED:
            return
        self.status = ActivityStatus.ENDED
        self.version += 1

    def start(self, now: datetime) -> None:
        """開始搶答：準備中 → 進行中，記錄伺服器時間並遞增版本（003 FR-001）。

        不在準備中時拋出 `BUZZ_ALREADY_STARTED`，`details` 說明目前階段，活動不變。
        """
        if self.status != ActivityStatus.PREPARING:
            raise DomainError.of(
                ErrorCode.BUZZ_ALREADY_STARTED, [current_phase_detail(self.status)]
            )
        self.status = ActivityStatus.IN_PROGRESS
        self.started_at = now
        self.version += 1

    def results_available(self) -> bool:
        """已結束且曾開始搶答時才有搶答結果（003 FR-004）。"""
        return self.status == ActivityStatus.ENDED and self.started_at is not None

    def to_state_payload(self) -> dict[str, object]:
        """`activity.state_changed` 事件內容；後續子功能擴充欄位沿用（research R-03）。"""
        return {
            "activity_id": self.activity_id,
            "join_code": self.join_code,
            "status": self.status.value,
            "version": self.version,
            "results_available": self.results_available(),
        }


@dataclass
class Participant:
    """以學生身分加入活動的分頁。"""

    session_token: str
    nickname: str
    activity_id: str
    group_id: str
    joined_at: datetime
    last_seen: float
    left_at: datetime | None = None

    def is_online(self, now_monotonic: float, timeout_seconds: float) -> bool:
        """未按離開且最後連繫在逾時秒數內（含邊界）即為在線（FR-012）。"""
        return self.left_at is None and now_monotonic - self.last_seen <= timeout_seconds


@dataclass
class GroupRosterEntry:
    """組別列表的一列（唯讀投影）。"""

    group_id: str
    name: str
    online_count: int
    member_nicknames: list[str]

    def to_payload(self) -> dict[str, object]:
        """GET roster 回應與 roster.updated 推播共用的格式（contracts）。"""
        return {
            "group_id": self.group_id,
            "name": self.name,
            "online_count": self.online_count,
            "member_nicknames": list(self.member_nicknames),
        }

    @staticmethod
    def from_activity(
        activity: Activity, online_participants: list[Participant]
    ) -> list[GroupRosterEntry]:
        """依組別建立順序列出（含 0 人組），暱稱依加入時間排序且允許重複。

        對應 FR-010、AC-013、AC-028；`get_roster` 與 `roster.updated` 共用，確保內容一致。
        """
        entries: list[GroupRosterEntry] = []
        for group in activity.groups:
            members = sorted(
                (p for p in online_participants if p.group_id == group.group_id),
                key=lambda participant: participant.joined_at,
            )
            entries.append(
                GroupRosterEntry(
                    group_id=group.group_id,
                    name=group.name,
                    online_count=len(members),
                    member_nicknames=[member.nickname for member in members],
                )
            )
        return entries
