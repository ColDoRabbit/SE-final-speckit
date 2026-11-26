"""子功能 004：把已驗證的搶答結果建立成可逆解析的 CSV。"""

from __future__ import annotations

import csv
import io

from quiz_app.domain.buzz import QuestionResult
from quiz_app.domain.exports import CsvDocument
from quiz_app.domain.questions import QuestionKind
from quiz_app.services.result_export_service import ExportContext

# 公式注入防護（FR-012；research R-33）：以這些字元開頭的欄位會被試算表軟體當成公式或特殊輸入，
# 因此在前面加上 `'`。`'` 本身也列入，讓「去掉開頭一個 `'`」可以把任何欄位還原成原始文字。
FORMULA_PREFIX = "'"
FORMULA_TRIGGERS = ("=", "+", "-", "@", "\t", "\r", FORMULA_PREFIX)


def neutralize_formula(value: str) -> str:
    """以公式觸發字元開頭的欄位前加 `'`；其餘原樣回傳。"""
    if value.startswith(FORMULA_TRIGGERS):
        return FORMULA_PREFIX + value
    return value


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
                    "" if winner is None else neutralize_formula(winner.group_name),
                    neutralize_formula(self._answer_text(result)),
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
