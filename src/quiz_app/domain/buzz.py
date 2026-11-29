"""子功能 003 的搶答模型（data-model.md；diagrams/003-class.puml 的 domain 套件）。

一個活動在開始搶答時建立一份 `BuzzBoard`，之後所有判定都在這裡完成。判定方法皆為同步、
不含 `await`，在單一事件迴圈中天然不可分割（001 R-05、research R-23）。學生、老師與結果
三種輸出都由白名單欄位組成，學生的內容一定不含答案，也只描述學生自己的組別
（research R-25、R-37）。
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
    """一筆有效作答：每組每題最多一筆，同一題可有多組（FR-009、FR-010、FR-017）。

    是否搶答成功由該題作答清單中的順序決定（第一筆），`Submission` 本身不記錄成敗（research R-37）。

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
    """一個活動的作答總覽：每題依伺服器收到順序保存的所有有效作答（FR-008 ~ FR-010、FR-017）。

    每題的第一筆為搶答成功；之後收到的作答照常保存，但不改變搶答成功的組別（research R-37）。
    `version` 為老師總覽的版本：建立時為 1，每筆有效作答加 1；學生使用只隨本組變動的
    `group_version`，不透露其他組的作答次數（research R-24、R-37）。
    """

    activity_id: str
    questions: list[BuzzQuestion]
    groups: list[BuzzGroup]
    version: int = 1
    _submissions: dict[int, list[Submission]] = field(default_factory=dict, repr=False)

    def question(self, number: int) -> BuzzQuestion:
        """依題號找題目；不存在時拋出 `QUESTION_NOT_FOUND`。"""
        for question in self.questions:
            if question.number == number:
                return question
        detail = ValidationError("question_number", f"第 {number} 題不存在")
        raise DomainError.of(ErrorCode.QUESTION_NOT_FOUND, [detail])

    def record(self, submission: Submission) -> Submission:
        """保存一筆作答；同步、不含 `await`（research R-23）。

        同組已送出這一題時拋出 `ALREADY_SUBMITTED`，不保存、`version` 不變（FR-009）。
        否則不論其他組是否已送出，都依收到順序加到該題清單的最後並遞增 `version`（FR-010）。
        """
        self.question(submission.question_number)
        entries = self._submissions.setdefault(submission.question_number, [])
        if any(entry.group_id == submission.group_id for entry in entries):
            raise DomainError.of(ErrorCode.ALREADY_SUBMITTED)
        entries.append(submission)
        self.version += 1
        return submission

    def winner_of(self, number: int) -> Submission | None:
        """該題的第一筆作答（搶答成功）；沒有作答時為 None。之後的作答不會改變它（FR-008）。"""
        entries = self._submissions.get(number)
        return entries[0] if entries else None

    def submissions_of(self, number: int) -> list[Submission]:
        """該題依伺服器收到順序排列的所有有效作答（FR-014、research R-37）。"""
        return list(self._submissions.get(number, []))

    def group_version(self, group_id: str) -> int:
        """學生用的組別版本：1 ＋ 該組有效作答數；其他組送出時不變（research R-37）。"""
        own = sum(
            1
            for entries in self._submissions.values()
            for entry in entries
            if entry.group_id == group_id
        )
        return 1 + own

    def next_sequence(self) -> int:
        """下一筆有效作答的順序（目前所有有效作答筆數 + 1，含未搶答成功者）。"""
        return sum(len(entries) for entries in self._submissions.values()) + 1

    def results(self) -> list[QuestionResult]:
        """依題目順序的搶答結果，每題只取搶答成功的作答（FR-015、research R-27）。"""
        return [
            QuestionResult(question, self.winner_of(question.number)) for question in self.questions
        ]

    def to_progress_payload(self, group_id: str) -> dict[str, object]:
        """學生用（`buzz.progress`），只描述指定組別：白名單欄位（research R-25、R-37）。

        每題只有題號、子填空編號與本組是否已送出；不含任何答案、題型、組別 id、暱稱，
        也不含其他組是否作答、是否已被搶答或由哪一組搶到。
        """
        return {
            "activity_id": self.activity_id,
            "version": self.group_version(group_id),
            "questions": [
                {
                    "number": question.number,
                    "blank_labels": list(question.blank_labels),
                    "submitted": any(
                        entry.group_id == group_id
                        for entry in self._submissions.get(question.number, [])
                    ),
                }
                for question in self.questions
            ],
        }

    def to_board_payload(self) -> dict[str, object]:
        """老師用（`buzz.board`）：所有組別與每題依收到順序的所有作答（FR-014、AC-021、AC-030）。"""
        return {
            "activity_id": self.activity_id,
            "version": self.version,
            "groups": [{"group_id": group.group_id, "name": group.name} for group in self.groups],
            "questions": [self._board_row(question) for question in self.questions],
        }

    def to_result_payload(self) -> dict[str, object]:
        """搶答結束後的結果（`BuzzResultView`，FR-015）：只含每題搶答成功的作答（AC-031）。"""
        return {
            "activity_id": self.activity_id,
            "questions": [result.to_payload() for result in self.results()],
        }

    def _board_row(self, question: BuzzQuestion) -> dict[str, object]:
        entries = self._submissions.get(question.number, [])
        winner = entries[0] if entries else None
        return {
            "number": question.number,
            "kind": question.kind.value,
            "blank_labels": list(question.blank_labels),
            "taken": winner is not None,
            "winner_group_name": winner.group_name if winner is not None else None,
            "winner": winner.to_board_entry() if winner is not None else None,
            "submissions": [
                {**entry.to_board_entry(), "is_winner": index == 0}
                for index, entry in enumerate(entries)
            ],
        }


def _answer_payload(answer: BlankAnswer) -> dict[str, object]:
    return {"label": answer.label, "text": answer.text}


def _to_utc_text(moment: datetime) -> str:
    """ISO 8601、UTC、以 Z 結尾（與 002 的 imported_at 相同格式）。"""
    return moment.astimezone(UTC).isoformat().replace("+00:00", "Z")
