"""學生加入、離開與 heartbeat（FR-006 ~ FR-009、FR-015 ~ FR-017、FR-021）。

加入的檢查順序依 contracts/http-api.md「加入檢查順序」表，遇到第一個錯誤就停止。
方法皆為同步且不含 await：在單一事件迴圈中天然不可分割（research R-05）。
"""

from __future__ import annotations

from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.errors import DomainError, ErrorCode, ValidationError
from quiz_app.domain.models import Activity, Participant, Session
from quiz_app.infra.clock import Clock
from quiz_app.realtime.events import EventPublisher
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
        return participant

    def leave(self, session: Session) -> None:
        """按下「離開活動」：立即不計入在線人數；可重複呼叫（FR-021）。"""
        participant = self._participant_registry.find_by_session(session.token)
        if participant is None or participant.left_at is not None:
            return
        participant.left_at = self._clock.now()

    def heartbeat(self, session: Session) -> ActivityStatus | None:
        """更新最後連繫時間並回傳所屬活動狀態；未加入時回傳 None。已離開者不會因此恢復在線。"""
        participant = self._participant_registry.find_by_session(session.token)
        if participant is None:
            return None
        if participant.left_at is None:
            participant.last_seen = self._clock.monotonic()
        activity = self._activity_repository.find_activity_by_id(participant.activity_id)
        return activity.status if activity is not None else None
