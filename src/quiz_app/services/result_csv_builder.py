"""子功能 004：把已驗證的搶答結果建立成可逆解析的 CSV。"""

from __future__ import annotations

import csv
import io

from quiz_app.domain.buzz import QuestionResult
from quiz_app.domain.exports import CsvDocument
from quiz_app.domain.questions import QuestionKind
from quiz_app.services.result_export_service import ExportContext


class ResultCsvBuilder:
    """輸出每題一列；CSV quoting 一律交由標準函式庫處理。"""

    def build(self, context: ExportContext) -> CsvDocument:
        output = io.StringIO(newline="")
        writer = csv.writer(output, lineterminator="\r\n")
        writer.writerow(["題號", "搶答成功組別", "答案"])
        for result in context.results:
            winner = result.winner
            writer.writerow(
                [
                    result.question.number,
                    "" if winner is None else winner.group_name,
                    self._answer_text(result),
                ]
            )
        return CsvDocument(
            filename=f"buzz-results-{context.activity.join_code}.csv",
            content=output.getvalue(),
        )

    @staticmethod
    def _answer_text(result: QuestionResult) -> str:
        winner = result.winner
        if winner is None:
            return ""
        answers = {answer.label: answer.text for answer in winner.answers}
        if result.question.kind is QuestionKind.SINGLE:
            return answers[None]
        return "；".join(
            f"（{label}）{answers[label]}" for label in result.question.blank_labels
        )
