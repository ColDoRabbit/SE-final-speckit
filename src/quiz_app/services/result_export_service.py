"""子功能 004：驗證題目與搶答結果的一致性，並建立寫回內容。"""

from __future__ import annotations

from dataclasses import dataclass

from quiz_app.domain.buzz import QuestionResult
from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.errors import DomainError, ErrorCode, ValidationError
from quiz_app.domain.exports import ExportSummary
from quiz_app.domain.models import Activity, Session
from quiz_app.domain.questions import CellPosition, CellWrite, QuestionSet
from quiz_app.integrations.guided_notes_gateway import GuidedNotesGateway
from quiz_app.repositories.activity_repository import ActivityRepository
from quiz_app.repositories.buzz_repository import BuzzRepository
from quiz_app.repositories.question_repository import QuestionRepository


@dataclass(frozen=True)
class ExportContext:
    """同一活動且已完整驗證的活動、題目位置與逐題結果。"""

    activity: Activity
    question_set: QuestionSet
    results: list[QuestionResult]


class ResultExportService:
    """老師匯出的伺服器權威檢查與題號／label 對應。"""

    def __init__(
        self,
        activity_repository: ActivityRepository,
        question_repository: QuestionRepository,
        buzz_repository: BuzzRepository,
        gateway: GuidedNotesGateway,
    ) -> None:
        self._activity_repository = activity_repository
        self._question_repository = question_repository
        self._buzz_repository = buzz_repository
        self._gateway = gateway

    def export_context(self, session: Session) -> ExportContext:
        """取得最近一場可匯出的完整資料；每次請求重新檢查角色與階段。"""
        if session.role is not Role.TEACHER:
            raise DomainError.of(ErrorCode.FORBIDDEN)
        activity = self._activity_repository.find_latest_activity()
        if activity is None:
            raise DomainError.of(ErrorCode.NO_CURRENT_ACTIVITY)
        if not activity.results_available():
            raise _results_not_available(activity)

        question_set = self._question_repository.find_by_activity(activity.activity_id)
        board = self._buzz_repository.find_by_activity(activity.activity_id)
        if question_set is None:
            raise _mismatch("找不到這場活動匯入的題目清單")
        if board is None:
            raise _mismatch("找不到這場活動的搶答結果")
        if (
            question_set.activity_id != activity.activity_id
            or board.activity_id != activity.activity_id
        ):
            raise _mismatch("活動、題目清單與搶答結果不屬於同一場活動")

        results = board.results()
        self._build_writes(question_set, results)
        return ExportContext(activity, question_set, results)

    async def export_to_sheet(self, session: Session) -> ExportSummary:
        """把成功答案批次寫回；空結果成功但不發出 Google 請求。"""
        context = self.export_context(session)
        writes = self._build_writes(context.question_set, context.results)
        if writes:
            await self._gateway.write_cells(context.question_set.source, writes)
        source = context.question_set.source
        return ExportSummary(
            activity_id=context.activity.activity_id,
            spreadsheet_title=source.spreadsheet_title,
            worksheet_title=source.worksheet_title,
            written_question_count=sum(result.winner is not None for result in context.results),
            written_cell_count=len(writes),
        )

    @staticmethod
    def _build_writes(
        question_set: QuestionSet, results: list[QuestionResult]
    ) -> list[CellWrite]:
        """完成全部唯一對應後回傳 writes；任何錯誤都在外部寫入前發生。"""
        question_numbers = [question.number for question in question_set.questions]
        result_numbers = [result.question.number for result in results]
        if len(set(question_numbers)) != len(question_numbers):
            raise _mismatch("匯入題目有重複題號")
        if len(set(result_numbers)) != len(result_numbers):
            raise _mismatch("搶答結果有重複題號")
        if question_numbers != result_numbers:
            raise _mismatch("匯入題目的題號或順序與搶答結果不一致")

        writes: list[CellWrite] = []
        used_cells: dict[CellPosition, tuple[int, int | None]] = {}
        for question, result in zip(question_set.questions, results, strict=True):
            number = question.number
            if question.kind is not result.question.kind:
                raise _mismatch(f"第 {number} 題的題型與搶答結果不一致", number)

            labels = [blank.label for blank in question.blanks]
            result_labels = list(result.question.blank_labels)
            if len(set(labels)) != len(labels):
                raise _mismatch(f"第 {number} 題有重複的子填空標籤", number)
            if len(set(result_labels)) != len(result_labels) or set(labels) != set(result_labels):
                raise _mismatch(f"第 {number} 題的子填空標籤與搶答結果不一致", number)

            for blank in question.blanks:
                previous = used_cells.get(blank.cell)
                if previous is not None:
                    previous_number, previous_label = previous
                    raise _mismatch(
                        f"第 {number} 題與第 {previous_number} 題使用同一個作答位置"
                        f"（標籤 {_label_text(previous_label)}）",
                        number,
                    )
                used_cells[blank.cell] = (number, blank.label)

            winner = result.winner
            if winner is None:
                continue
            if winner.activity_id != question_set.activity_id:
                raise _mismatch(f"第 {number} 題的答案屬於其他活動", number)
            if winner.question_number != number:
                raise _mismatch(f"第 {number} 題的答案題號不一致", number)

            answer_labels = [answer.label for answer in winner.answers]
            if len(set(answer_labels)) != len(answer_labels):
                raise _mismatch(f"第 {number} 題有重複的答案標籤", number)
            if set(answer_labels) != set(labels):
                missing = [label for label in labels if label not in set(answer_labels)]
                if missing:
                    detail = f"第 {number} 題缺少子填空 {_label_text(missing[0])} 的答案"
                else:
                    detail = f"第 {number} 題包含不屬於題目的答案標籤"
                raise _mismatch(detail, number)
            answers = {answer.label: answer.text for answer in winner.answers}
            writes.extend(CellWrite(blank.cell, answers[blank.label]) for blank in question.blanks)
        return writes


# 拒絕匯出時依最近一場活動的階段補充說明（contracts/http-api.md）；
# 沿用 RESULTS_NOT_AVAILABLE，不新增錯誤碼。
# ENDED 只會在「準備中就結束、從未開始搶答」時進到這裡（Activity.results_available）。
_NOT_AVAILABLE_DETAILS: dict[ActivityStatus, str] = {
    ActivityStatus.PREPARING: (
        "最近一場活動仍在準備中，尚未開始搶答，沒有可匯出的結果；請開始並結束搶答後再匯出。"
        "建立新活動後，先前活動的結果不能再匯出。"
    ),
    ActivityStatus.IN_PROGRESS: "搶答仍在進行中；請先按「結束搶答」，再寫回或下載結果。",
    ActivityStatus.ENDED: (
        "這場活動沒有開始搶答就結束了，沒有可匯出的結果；"
        "請建立新活動、匯入題目並完成搶答後再匯出。"
    ),
}


def _results_not_available(activity: Activity) -> DomainError:
    detail = ValidationError("status", _NOT_AVAILABLE_DETAILS[activity.status])
    return DomainError.of(ErrorCode.RESULTS_NOT_AVAILABLE, [detail])


def _mismatch(message: str, question_number: int | None = None) -> DomainError:
    field = "questions" if question_number is None else f"questions.{question_number}"
    return DomainError.of(ErrorCode.EXPORT_DATA_MISMATCH, [ValidationError(field, message)])


def _label_text(label: int | None) -> str:
    return "單題" if label is None else f"（{label}）"
