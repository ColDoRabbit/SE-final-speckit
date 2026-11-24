"""各活動的題目清單（FR-014、FR-016；僅記憶體，伺服器重新啟動即清空）。"""

from __future__ import annotations

from quiz_app.domain.questions import QuestionSet


class QuestionRepository:
    """以 activity_id 為鍵保存題目清單；新活動自然沒有題目。"""

    def __init__(self) -> None:
        self._sets: dict[str, QuestionSet] = {}

    def save(self, question_set: QuestionSet) -> None:
        """整份取代該活動的題目清單（單一指派，不會部分更新）。"""
        self._sets[question_set.activity_id] = question_set

    def find_by_activity(self, activity_id: str) -> QuestionSet | None:
        """該活動目前的題目清單；尚未匯入時回傳 None。"""
        return self._sets.get(activity_id)
