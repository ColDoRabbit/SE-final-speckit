"""搶答的送出與作答表（子功能 003 FR-005 ~ FR-011、FR-013；contracts/http-api.md）。

「誰最快」以伺服器處理請求的順序決定：`submit` 從讀取狀態到 `BuzzBoard.record` 都是同步且不含
`await`，在單一事件迴圈中不會被其他請求插隊（001 R-05、research R-23）。學生拿到的內容一律由
`BuzzBoard.to_progress_payload(group_id)` 的白名單產生，只描述學生自己的組別：搶答結束前不含
任何答案，也不含其他組的作答狀況；`buzz.progress` 只推播給送出者的組別（research R-25、R-37）。
"""

from __future__ import annotations

import uuid

from quiz_app.domain.buzz import BuzzBoard, Submission
from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.models import Activity, Participant, Session
from quiz_app.infra.clock import Clock
from quiz_app.realtime.events import Audience, EventPublisher, EventType, ServerEvent
from quiz_app.repositories.activity_repository import ActivityRepository
from quiz_app.repositories.buzz_repository import BuzzRepository
from quiz_app.services.input_validator import InputValidator
from quiz_app.services.membership_service import MembershipService


class BuzzService:
    """學生送出答案、取得作答表；判定交給 `BuzzBoard.record`。"""

    def __init__(
        self,
        membership_service: MembershipService,
        activity_repository: ActivityRepository,
        buzz_repository: BuzzRepository,
        input_validator: InputValidator,
        clock: Clock,
        publisher: EventPublisher,
    ) -> None:
        self._membership_service = membership_service
        self._activity_repository = activity_repository
        self._buzz_repository = buzz_repository
        self._input_validator = input_validator
        self._clock = clock
        self._publisher = publisher

    def submit(self, session: Session, question_number: int, answers: list[str]) -> Submission:
        """代表學生所屬組別送出一題答案（contracts 的檢查順序 3 ~ 9）。

        同步、不含 `await`（research R-23）；任何錯誤都不產生作答紀錄、不推播。其他組已送出或
        已搶答成功的題目照常保存（FR-010）。成功時推播 `buzz.progress`（只給送出者的組別）與
        `buzz.board`（老師），其他組的學生不會收到任何事件（research R-37）。
        """
        participant = self._require_member(session)
        activity, board = self._require_started(participant)
        if activity.status is ActivityStatus.ENDED:
            raise DomainError.of(ErrorCode.BUZZ_ENDED)
        question = board.question(question_number)
        blank_answers = self._input_validator.validate_answers(question, answers)
        submission = board.record(
            Submission(
                submission_id=str(uuid.uuid4()),
                activity_id=activity.activity_id,
                question_number=question.number,
                group_id=participant.group_id,
                group_name=_group_name(activity, participant),
                session_token=session.token,
                nickname=participant.nickname,
                answers=blank_answers,
                received_at=self._clock.now(),
                sequence=board.next_sequence(),
            )
        )
        self._publish_submission(board, participant.group_id)
        return submission

    def get_sheet(self, session: Session) -> dict[str, object]:
        """學生的作答表（FR-013）：本組各題是否已送出、本組名稱與活動階段。

        不含任何答案與其他組的作答狀況；`version` 為組別專屬的版本（research R-37）。
        """
        participant = self._require_member(session)
        activity, board = self._require_started(participant)
        return {
            **board.to_progress_payload(participant.group_id),
            "status": activity.status.value,
            "own_group_name": _group_name(activity, participant),
        }

    def get_board(self, session: Session) -> dict[str, object] | None:
        """老師的作答總覽（FR-014、FR-016）：最近一場活動的狀態與每題所有組的作答。

        活動結束後仍回傳同一份總覽，直到老師建立新活動（新活動尚未開始搶答時為 None）。
        只有老師可以取得；學生在控制器與這裡都會被拒絕（憲章原則 IV）。
        """
        if session.role is not Role.TEACHER:
            raise DomainError.of(ErrorCode.FORBIDDEN)
        activity = self._activity_repository.find_latest_activity()
        if activity is None:
            return None
        board = self._buzz_repository.find_by_activity(activity.activity_id)
        if board is None:
            return None
        return {"activity": activity.to_state_payload(), **board.to_board_payload()}

    def get_results(self, session: Session) -> dict[str, object]:
        """搶答結果（FR-015）：學生所屬活動已結束且曾開始搶答時才提供。

        其他情況回 `RESULTS_NOT_AVAILABLE`。

        已離開的學生視為未加入（`NOT_IN_GROUP`），重新整理後回到加入畫面。結果每題只含搶答成功的
        作答（AC-031），以子填空編號對應 002 的填空位置，供 004 沿用（research R-27）。
        """
        participant = self._require_member(session)
        activity = self._activity_repository.find_activity_by_id(participant.activity_id)
        if activity is None:
            raise DomainError.of(ErrorCode.NOT_IN_GROUP)
        board = self._buzz_repository.find_by_activity(activity.activity_id)
        if not activity.results_available() or board is None:
            raise DomainError.of(ErrorCode.RESULTS_NOT_AVAILABLE)
        return board.to_result_payload()

    def progress_events(self, session: Session) -> list[ServerEvent]:
        """WebSocket 連線時的初始快照（FR-003；AC-022）。

        在 001 的 `activity.state_changed` 之後送出。

        學生：所屬活動已開始搶答（進行中或已結束）時送自己組別的 `buzz.progress`
        （不含答案與其他組的作答狀況，research R-37）。
        老師：最近一場活動有作答總覽時送 `buzz.board`（活動結束後仍送，FR-016）。
        """
        if session.role is Role.TEACHER:
            latest = self._activity_repository.find_latest_activity()
            board = self._buzz_repository.find_by_activity(latest.activity_id) if latest else None
            if board is None:
                return []
            return [ServerEvent(type=EventType.BUZZ_BOARD, payload=board.to_board_payload())]
        participant = self._membership_service.get_participant(session)
        if participant is None or participant.left_at is not None:
            return []
        board = self._buzz_repository.find_by_activity(participant.activity_id)
        if board is None:
            return []
        payload = board.to_progress_payload(participant.group_id)
        return [ServerEvent(type=EventType.BUZZ_PROGRESS, payload=payload)]

    def _require_member(self, session: Session) -> Participant:
        """學生身分、已加入某一組且未離開（FR-005）。"""
        if session.role is not Role.STUDENT:
            raise DomainError.of(ErrorCode.FORBIDDEN)
        participant = self._membership_service.get_participant(session)
        if participant is None or participant.left_at is not None:
            raise DomainError.of(ErrorCode.NOT_IN_GROUP)
        return participant

    def _require_started(self, participant: Participant) -> tuple[Activity, BuzzBoard]:
        """學生所屬活動已開始搶答（進行中或已結束）；準備中或從未開始時 `BUZZ_NOT_STARTED`。"""
        activity = self._activity_repository.find_activity_by_id(participant.activity_id)
        if activity is None:
            raise DomainError.of(ErrorCode.NOT_IN_GROUP)
        board = self._buzz_repository.find_by_activity(activity.activity_id)
        if activity.status is ActivityStatus.PREPARING or board is None:
            raise DomainError.of(ErrorCode.BUZZ_NOT_STARTED)
        return activity, board

    def _publish_submission(self, board: BuzzBoard, group_id: str) -> None:
        """本組的 `buzz.progress` 只推播給本組學生，老師收到 `buzz.board`（research R-37）。"""
        self._publisher.publish(
            ServerEvent(type=EventType.BUZZ_PROGRESS, payload=board.to_progress_payload(group_id)),
            Audience(activity_id=board.activity_id, role=Role.STUDENT, group_id=group_id),
        )
        self._publisher.publish(
            ServerEvent(type=EventType.BUZZ_BOARD, payload=board.to_board_payload()),
            Audience(role=Role.TEACHER),
        )


def _group_name(activity: Activity, participant: Participant) -> str:
    for group in activity.groups:
        if group.group_id == participant.group_id:
            return group.name
    raise DomainError.of(ErrorCode.NOT_IN_GROUP)  # 組別在活動建立後不變，正常情況不會發生
