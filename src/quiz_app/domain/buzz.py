"""子功能 003 的搶答模型（data-model.md；diagrams/003-class.puml 的 domain 套件）。

一個活動在開始搶答時建立一份 `BuzzBoard`，之後所有判定都在這裡完成。判定方法皆為同步、
不含 `await`，在單一事件迴圈中天然不可分割（001 R-05、research R-23）。學生、老師與結果
三種輸出都由白名單欄位組成，學生的內容一定不含答案（research R-25）。
本模組不得 import 任何網路或 Google 套件。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime

from quiz_app.domain.errors import DomainError, ErrorCode, ValidationError
from quiz_app.domain.questions import QuestionKind


@dataclass(frozen=True)
class BuzzQuestion:
    """搶答用的一題：只有題號、題型與子填空編號，不含填空位置與題目敘述。

    `blank_labels` 與 002 `Blank.label` 相同：單題為 `[None]`，題組為 `[1, 2, …]`。
    """

    number: int
    kind: QuestionKind
    blank_labels: list[int | None]


@dataclass(frozen=True)
class BuzzGroup:
    """開始搶答時的組別（活動建立後組別不變）。"""

    group_id: str
    name: str


@dataclass(frozen=True)
class BlankAnswer:
    """一個子填空的答案；`label` 與 `BuzzQuestion.blank_labels` 一一對應（004 據此找填空位置）。"""

    label: int | None
    text: str


@dataclass(frozen=True)
class Submission:
    """搶答成功的作答，每題最多一筆（FR-010、FR-017）。

    `received_at`、`sequence` 由伺服器決定（FR-008）；`session_token` 只在伺服器內使用。
    """

    submission_id: str
    activity_id: str
    question_number: int
    group_id: str
    group_name: str
    session_token: str
    nickname: str
    answers: list[BlankAnswer]
    received_at: datetime
    sequence: int

    def to_board_entry(self) -> dict[str, object]:
        """老師總覽中的一筆作答（contracts `winner`）；不含 `session_token`。"""
        return {
            "group_id": self.group_id,
            "group_name": self.group_name,
            "nickname": self.nickname,
            "answers": [_answer_payload(answer) for answer in self.answers],
            "received_at": _to_utc_text(self.received_at),
            "sequence": self.sequence,
        }


@dataclass(frozen=True)
class QuestionResult:
    """搶答結果的一題（research R-27，供 004 沿用）；沒有組別搶到時 `winner` 為 None。"""

    question: BuzzQuestion
    winner: Submission | None

    def to_payload(self) -> dict[str, object]:
        """`BuzzResultView` 的一題：題號、題型、搶到的組別與答案；不含暱稱與 session。"""
        winner = self.winner
        return {
            "number": self.question.number,
            "kind": self.question.kind.value,
            "winner_group_name": winner.group_name if winner is not None else None,
            "answers": (
                [_answer_payload(answer) for answer in winner.answers]
                if winner is not None
                else None
            ),
        }


@dataclass
class BuzzBoard:
    """一個活動的作答總覽：每題搶答成功的作答（FR-008 ~ FR-010）。

    `version` 建立時為 1，每次有組別搶答成功加 1（research R-24）。
    """

    activity_id: str
    questions: list[BuzzQuestion]
    groups: list[BuzzGroup]
    version: int = 1
    _winners: dict[int, Submission] = field(default_factory=dict, repr=False)

    def question(self, number: int) -> BuzzQuestion:
        """依題號找題目；不存在時拋出 `QUESTION_NOT_FOUND`。"""
        for question in self.questions:
            if question.number == number:
                return question
        detail = ValidationError("question_number", f"第 {number} 題不存在")
        raise DomainError.of(ErrorCode.QUESTION_NOT_FOUND, [detail])

    def record(self, submission: Submission) -> Submission:
        """判定並保存；同步、不含 `await`（research R-23）。

        該題已有作答時：同組 `ALREADY_SUBMITTED`、其他組 `QUESTION_ALREADY_TAKEN`
        （`details` 含搶到的組別）；被拒絕時不保存、`version` 不變。
        否則保存為搶答成功並遞增 `version`。
        """
        self.question(submission.question_number)
        existing = self._winners.get(submission.question_number)
        if existing is not None:
            if existing.group_id == submission.group_id:
                raise DomainError.of(ErrorCode.ALREADY_SUBMITTED)
            detail = ValidationError("question_number", f"已被{existing.group_name}搶答")
            raise DomainError.of(ErrorCode.QUESTION_ALREADY_TAKEN, [detail])
        self._winners[submission.question_number] = submission
        self.version += 1
        return submission

    def winner_of(self, number: int) -> Submission | None:
        """該題搶答成功的作答；尚未被搶答時為 None。"""
        return self._winners.get(number)

    def next_sequence(self) -> int:
        """下一筆成功作答的順序（目前成功筆數 + 1）。"""
        return len(self._winners) + 1

    def results(self) -> list[QuestionResult]:
        """依題目順序的搶答結果（research R-27）。"""
        return [
            QuestionResult(question, self._winners.get(question.number))
            for question in self.questions
        ]

    def to_progress_payload(self) -> dict[str, object]:
        """學生用（`buzz.progress`）：白名單欄位（research R-25）。

        不含任何答案、題型、組別 id 或暱稱；本組狀態由前端比對 `winner_group_name` 得出。
        """
        return {
            "activity_id": self.activity_id,
            "version": self.version,
            "questions": [
                {
                    "number": question.number,
                    "blank_labels": list(question.blank_labels),
                    "taken": self._winner_name(question.number) is not None,
                    "winner_group_name": self._winner_name(question.number),
                }
                for question in self.questions
            ],
        }

    def to_board_payload(self) -> dict[str, object]:
        """老師用（`buzz.board`）：所有組別與每題搶答成功的作答（FR-014、AC-021）。"""
        return {
            "activity_id": self.activity_id,
            "version": self.version,
            "groups": [{"group_id": group.group_id, "name": group.name} for group in self.groups],
            "questions": [self._board_row(question) for question in self.questions],
        }

    def to_result_payload(self) -> dict[str, object]:
        """搶答結束後的結果（`BuzzResultView`，FR-015）。"""
        return {
            "activity_id": self.activity_id,
            "questions": [result.to_payload() for result in self.results()],
        }

    def _winner_name(self, number: int) -> str | None:
        winner = self._winners.get(number)
        return winner.group_name if winner is not None else None

    def _board_row(self, question: BuzzQuestion) -> dict[str, object]:
        winner = self._winners.get(question.number)
        return {
            "number": question.number,
            "kind": question.kind.value,
            "blank_labels": list(question.blank_labels),
            "taken": winner is not None,
            "winner_group_name": winner.group_name if winner is not None else None,
            "winner": winner.to_board_entry() if winner is not None else None,
        }


def _answer_payload(answer: BlankAnswer) -> dict[str, object]:
    return {"label": answer.label, "text": answer.text}


def _to_utc_text(moment: datetime) -> str:
    """ISO 8601、UTC、以 Z 結尾（與 002 的 imported_at 相同格式）。"""
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")
