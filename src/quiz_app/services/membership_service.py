"""學生加入、離開、heartbeat 與在線人數（FR-006 ~ FR-012、FR-015 ~ FR-017、FR-021）。

加入的檢查順序依 contracts/http-api.md「加入檢查順序」表，遇到第一個錯誤就停止。
人數一有變動就推播 `roster.updated` 給老師：加入、換組、離開時立即推播；逾時由
PresenceSweeper 呼叫 `expire_stale()` 偵測後推播。
方法皆為同步且不含 await：在單一事件迴圈中天然不可分割（research R-05）。
"""

from __future__ import annotations

from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.errors import DomainError, ErrorCode, ValidationError
from quiz_app.domain.models import Activity, GroupRosterEntry, Participant, Session
from quiz_app.infra.clock import Clock
from quiz_app.realtime.events import Audience, EventPublisher, EventType, ServerEvent
from quiz_app.repositories.activity_repository import ActivityRepository
from quiz_app.repositories.participant_registry import ParticipantRegistry
from quiz_app.services.input_validator import InputValidator


class MembershipService:
    """管理學生參與者；在線判定以 last_seen 與 left_at 為準（FR-012）。"""

    PRESENCE_TIMEOUT_SECONDS: float = 30

    def __init__(
        self,
        activity_repository: ActivityRepository,
        participant_registry: ParticipantRegistry,
        input_validator: InputValidator,
        publisher: EventPublisher,
        clock: Clock,
    ) -> None:
        self._activity_repository = activity_repository
        self._participant_registry = participant_registry
        self._input_validator = input_validator
        self._publisher = publisher
        self._clock = clock
        # 每個活動上次推播時的在線 token 集合，用來判斷是否需要再推播。
        self._last_published_online: dict[str, frozenset[str]] = {}

    def get_joinable_activity(self, join_code: str) -> Activity:
        """檢查步驟 1～3：代碼格式、活動存在、活動未結束。"""
        code = join_code.strip()
        errors = self._input_validator.validate_join_code(code)
        if errors:
            raise DomainError.of(ErrorCode.INVALID_JOIN_CODE, errors)
        activity = self._activity_repository.find_activity_by_join_code(code)
        if activity is None:
            raise DomainError.of(ErrorCode.ACTIVITY_NOT_FOUND)
        if not activity.is_joinable():
            raise DomainError.of(ErrorCode.ACTIVITY_ENDED)
        return activity

    def get_participant(self, session: Session) -> Participant | None:
        return self._participant_registry.find_by_session(session.token)

    def join_group(
        self, session: Session, join_code: str, group_name: str, nickname: str
    ) -> Participant:
        """依 7 步驟檢查後加入；同一分頁重新加入時更新原紀錄，不重複計算（FR-009）。"""
        if session.role is not Role.STUDENT:
            raise DomainError.of(ErrorCode.FORBIDDEN)
        activity = self.get_joinable_activity(join_code)

        name = self._input_validator.normalize_name(group_name)
        if not name:
            raise DomainError.of(ErrorCode.GROUP_REQUIRED)
        group = activity.find_group_by_name(name)
        if group is None:
            raise DomainError.of(
                ErrorCode.GROUP_NOT_FOUND,
                [ValidationError(field="group_name", message=f"沒有名為「{name}」的組別。")],
            )

        nickname_errors = self._input_validator.validate_nickname(nickname)
        if nickname_errors:
            raise DomainError.of(ErrorCode.INVALID_NICKNAME, nickname_errors)

        existing = self._participant_registry.find_by_session(session.token)
        switching_within_activity = (
            existing is not None
            and existing.activity_id == activity.activity_id
            and existing.group_id != group.group_id
        )
        # 進行中時鎖定組別；曾離開的學生重新加入也只能回原組別（FR-017）。
        if switching_within_activity and activity.is_group_locked():
            raise DomainError.of(ErrorCode.GROUP_LOCKED)

        participant = Participant(
            session_token=session.token,
            nickname=self._input_validator.normalize_name(nickname),
            activity_id=activity.activity_id,
            group_id=group.group_id,
            joined_at=self._clock.now(),
            last_seen=self._clock.monotonic(),
            left_at=None,
        )
        self._participant_registry.save(participant)
        if existing is not None and existing.activity_id != activity.activity_id:
            self._publish_roster(existing.activity_id)  # 從舊活動移出
        self._publish_roster(activity.activity_id)
        return participant

    def leave(self, session: Session) -> None:
        """按下「離開活動」：立即不計入在線人數並推播；可重複呼叫（FR-021、AC-014）。"""
        participant = self._participant_registry.find_by_session(session.token)
        if participant is None or participant.left_at is not None:
            return
        participant.left_at = self._clock.now()
        self._publish_roster(participant.activity_id)

    def heartbeat(self, session: Session) -> ActivityStatus | None:
        """更新最後連繫時間並回傳所屬活動狀態；未加入時回傳 None。已離開者不會因此恢復在線。"""
        participant = self._participant_registry.find_by_session(session.token)
        if participant is None:
            return None
        if participant.left_at is None:
            participant.last_seen = self._clock.monotonic()
        activity = self._activity_repository.find_activity_by_id(participant.activity_id)
        return activity.status if activity is not None else None

    def list_online_members(self, activity_id: str) -> dict[str, list[Participant]]:
        """以 group_id 分組的在線參與者（未按離開且 30 秒內有連繫，FR-012）。

        已結束的活動不計入任何學生（FR-022）：學生回到加入畫面後 heartbeat 仍會更新 last_seen，
        因此不能只看 last_seen。
        """
        activity = self._activity_repository.find_activity_by_id(activity_id)
        if activity is None or not activity.is_joinable():
            return {}
        now = self._clock.monotonic()
        members: dict[str, list[Participant]] = {}
        for participant in self._participant_registry.list_by_activity(activity_id):
            if participant.is_online(now, self.PRESENCE_TIMEOUT_SECONDS):
                members.setdefault(participant.group_id, []).append(participant)
        return members

    def expire_stale(self) -> set[str]:
        """與上次推播時的在線集合比對；有變動的活動各推播一次並回傳其 activity_id（AC-026）。"""
        changed: set[str] = set()
        for activity_id, previous in list(self._last_published_online.items()):
            if self._online_tokens(activity_id) != previous:
                self._publish_roster(activity_id)
                changed.add(activity_id)
        return changed

    def _online_tokens(self, activity_id: str) -> frozenset[str]:
        members = self.list_online_members(activity_id)
        return frozenset(p.session_token for group in members.values() for p in group)

    def _publish_roster(self, activity_id: str) -> None:
        activity = self._activity_repository.find_activity_by_id(activity_id)
        if activity is None:
            return
        online = [p for group in self.list_online_members(activity_id).values() for p in group]
        entries = GroupRosterEntry.from_activity(activity, online)
        payload: dict[str, object] = {
            "activity_id": activity_id,
            "groups": [entry.to_payload() for entry in entries],
        }
        self._publisher.publish(
            ServerEvent(type=EventType.ROSTER_UPDATED, payload=payload),
            Audience(activity_id=activity_id, role=Role.TEACHER),
        )
        self._last_published_online[activity_id] = frozenset(p.session_token for p in online)
