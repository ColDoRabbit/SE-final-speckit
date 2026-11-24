"""活動與組別管理（FR-003 ~ FR-005、FR-022；AC-005 ~ AC-007、AC-027、AC-029）。

方法皆為同步且不含 await：在單一事件迴圈中天然不可分割，因此不使用 asyncio.Lock（research R-05）。
"""

from __future__ import annotations

import secrets
import uuid
from collections.abc import Callable

from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.models import Activity, Group, GroupRosterEntry, Session
from quiz_app.infra.clock import Clock
from quiz_app.realtime.events import Audience, EventPublisher, EventType, ServerEvent
from quiz_app.repositories.activity_repository import ActivityRepository
from quiz_app.services.input_validator import InputValidator
from quiz_app.services.membership_service import MembershipService

JOIN_CODE_SPACE = 10**6
MAX_JOIN_CODE_ATTEMPTS = 50


class ActivityService:
    """建立活動、查詢目前活動；同一時間最多一場未結束的活動。"""

    def __init__(
        self,
        activity_repository: ActivityRepository,
        input_validator: InputValidator,
        publisher: EventPublisher,
        clock: Clock,
        membership_service: MembershipService,
        random_below: Callable[[int], int] = secrets.randbelow,
    ) -> None:
        self._activity_repository = activity_repository
        self._input_validator = input_validator
        self._publisher = publisher
        self._clock = clock
        self._membership_service = membership_service
        self._random_below = random_below

    def create_activity(
        self, session: Session, group_names: list[str], confirm_end_current: bool
    ) -> Activity:
        """依 tasks T044 的順序：確認 → 驗證 → 產生代碼 → 結束舊活動並推播 → 儲存。

        代碼在結束舊活動之前產生，產生失敗時舊活動不受影響。
        """
        self._require_teacher(session)
        current = self._activity_repository.find_current_activity()
        if current is not None and not confirm_end_current:
            raise DomainError.of(ErrorCode.CONFIRM_END_REQUIRED)

        errors = self._input_validator.validate_group_names(group_names)
        if errors:
            raise DomainError.of(ErrorCode.INVALID_GROUPS, errors)

        join_code = self._generate_unique_join_code()
        if current is not None:
            current.end()
            self._publisher.publish(
                ServerEvent(
                    type=EventType.ACTIVITY_STATE_CHANGED, payload=current.to_state_payload()
                ),
                Audience(activity_id=current.activity_id),
            )

        activity = Activity(
            activity_id=str(uuid.uuid4()),
            join_code=join_code,
            status=ActivityStatus.PREPARING,
            version=1,
            created_at=self._clock.now(),
            groups=[
                Group(group_id=str(uuid.uuid4()), name=self._input_validator.normalize_name(name))
                for name in group_names
            ],
        )
        self._activity_repository.save_activity(activity)
        return activity

    def get_current_activity(self, session: Session) -> Activity | None:
        """回傳目前未結束的活動，沒有則回傳 None。"""
        self._require_teacher(session)
        return self._activity_repository.find_current_activity()

    def get_roster(self, session: Session, activity_id: str) -> list[GroupRosterEntry]:
        """組別列表：所有組別（含 0 人組）、在線人數與暱稱（FR-010、FR-011）。"""
        self._require_teacher(session)
        activity = self._activity_repository.find_activity_by_id(activity_id)
        if activity is None:
            raise DomainError.of(ErrorCode.ACTIVITY_NOT_FOUND)
        members = self._membership_service.list_online_members(activity_id)
        online = [participant for group in members.values() for participant in group]
        return GroupRosterEntry.from_activity(activity, online)

    def _generate_unique_join_code(self) -> str:
        """6 碼數字（可有前導 0），在本次伺服器執行期間唯一（FR-004）。"""
        used = self._activity_repository.used_join_codes()
        for _ in range(MAX_JOIN_CODE_ATTEMPTS):
            code = f"{self._random_below(JOIN_CODE_SPACE):06d}"
            if code not in used:
                return code
        raise DomainError.of(ErrorCode.INTERNAL_ERROR)

    @staticmethod
    def _require_teacher(session: Session) -> None:
        # 控制器已用 RoleGuard 檢查；服務層再檢查一次，避免被其他呼叫端誤用（憲章原則 IV）。
        if session.role is not Role.TEACHER:
            raise DomainError.of(ErrorCode.FORBIDDEN)
