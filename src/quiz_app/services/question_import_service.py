"""QuestionImportService：匯入流程（FR-001、FR-002、FR-014、FR-016；research R-18）。

流程與 diagrams/002-sequence-import-questions.puml 相同：檢查老師角色 → 目前活動為準備中 →
解析網址 → 讀取工作表 → 解析 → 重新確認活動 → 整份取代。任何一步失敗都不保存，原題目清單不變。
"""

from __future__ import annotations

from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.models import Activity, Session
from quiz_app.domain.questions import QuestionSet, SheetUrl
from quiz_app.infra.clock import Clock
from quiz_app.integrations.guided_notes_gateway import GuidedNotesGateway
from quiz_app.repositories.activity_repository import ActivityRepository
from quiz_app.repositories.question_repository import QuestionRepository
from quiz_app.services.guided_notes_parser import GuidedNotesParser


class QuestionImportService:
    """匯入與查看目前活動的題目清單。"""

    def __init__(
        self,
        activity_repository: ActivityRepository,
        gateway: GuidedNotesGateway,
        parser: GuidedNotesParser,
        question_repository: QuestionRepository,
        clock: Clock,
    ) -> None:
        self._activities = activity_repository
        self._gateway = gateway
        self._parser = parser
        self._questions = question_repository
        self._clock = clock

    async def import_questions(self, session: Session, sheet_url: str) -> QuestionSet:
        """匯入並整份取代目前活動的題目清單（FR-014）。"""
        self._require_teacher(session)
        activity = self._require_preparing_activity()
        url = SheetUrl.parse(sheet_url)
        snapshot = await self._gateway.fetch_worksheet(url)
        questions = self._parser.parse(snapshot.grid)
        current = self._activities.find_current_activity()
        if (
            current is None
            or current.activity_id != activity.activity_id
            or current.status != ActivityStatus.PREPARING
        ):
            raise DomainError.of(ErrorCode.ACTIVITY_CHANGED)  # AC-023：丟棄這次結果
        email = None if snapshot.writable else self._gateway.service_account_email()
        question_set = QuestionSet(
            activity_id=activity.activity_id,
            source=snapshot.source,
            questions=questions,
            imported_at=self._clock.now(),
            writable=snapshot.writable,
            service_account_email=email,
        )
        self._questions.save(question_set)
        return question_set

    def get_question_set(self, session: Session) -> QuestionSet | None:
        """目前活動（準備中或進行中）的題目清單；沒有活動或尚未匯入時回傳 None（FR-019）。"""
        self._require_teacher(session)
        activity = self._activities.find_current_activity()
        if activity is None:
            return None
        return self._questions.find_by_activity(activity.activity_id)

    def _require_preparing_activity(self) -> Activity:
        """目前活動必須存在且為「準備中」（FR-002）。"""
        activity = self._activities.find_current_activity()
        if activity is None:
            raise DomainError.of(ErrorCode.NO_CURRENT_ACTIVITY)
        if activity.status != ActivityStatus.PREPARING:
            raise DomainError.of(ErrorCode.ACTIVITY_NOT_PREPARING)
        return activity

    @staticmethod
    def _require_teacher(session: Session) -> None:
        """防禦性檢查：端點已由 RoleGuard 檢查，服務層再確認一次（FR-001）。"""
        if session.role is not Role.TEACHER:
            raise DomainError.of(ErrorCode.FORBIDDEN)
