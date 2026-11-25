"""使用者輸入的業務規則驗證（FR-005、FR-006、FR-016；003 FR-007；憲章原則 I）。"""

from __future__ import annotations

import re

from quiz_app.domain.buzz import BlankAnswer, BuzzQuestion
from quiz_app.domain.errors import DomainError, ErrorCode, ValidationError

_JOIN_CODE_PATTERN = re.compile(r"[0-9]{6}")


class InputValidator:
    """驗證組別名稱、活動代碼、暱稱與搶答答案；錯誤訊息為繁體中文。"""

    MIN_GROUPS: int = 2
    MAX_GROUPS: int = 20
    MAX_NAME_LENGTH: int = 20
    MAX_ANSWER_LENGTH: int = 200

    def validate_answers(self, question: BuzzQuestion, answers: list[str]) -> list[BlankAnswer]:
        """驗證一題的作答並回傳去除前後空白後的答案（003 FR-007；data-model 驗證規則）。

        同步、不含 `await`（research R-23）。依 contracts 的檢查順序：先檢查未填寫
        （`INCOMPLETE_ANSWER`），再檢查答案數過多與超過 200 字（`INVALID_ANSWER`）；
        同一類的所有問題一起列在 `details`，不會只保存部分子填空。
        """
        labels = question.blank_labels
        missing = [
            ValidationError(f"answers[{index}]", _blank_message(label, "尚未填寫", "請輸入答案"))
            for index, label in enumerate(labels)
            if index >= len(answers) or not answers[index].strip()
        ]
        if missing:
            raise DomainError.of(ErrorCode.INCOMPLETE_ANSWER, missing)

        invalid: list[ValidationError] = []
        if len(answers) > len(labels):
            invalid.append(ValidationError("answers", f"這一題只有 {len(labels)} 個填空"))
        too_long = f"超過 {self.MAX_ANSWER_LENGTH} 字"
        for index, label in enumerate(labels):
            if len(answers[index].strip()) > self.MAX_ANSWER_LENGTH:
                message = _blank_message(label, too_long, f"答案{too_long}")
                invalid.append(ValidationError(f"answers[{index}]", message))
        if invalid:
            raise DomainError.of(ErrorCode.INVALID_ANSWER, invalid)

        return [BlankAnswer(label, answers[index].strip()) for index, label in enumerate(labels)]

    def normalize_name(self, name: str) -> str:
        """去除前後空白。"""
        return name.strip()

    def validate_group_names(self, names: list[str]) -> list[ValidationError]:
        """組別數 2～20；每個名稱去除前後空白後 1～20 字；不分大小寫不得重複。"""
        errors: list[ValidationError] = []
        if not self.MIN_GROUPS <= len(names) <= self.MAX_GROUPS:
            errors.append(
                ValidationError(
                    field="group_names",
                    message=(
                        f"組別數量必須介於 {self.MIN_GROUPS}～{self.MAX_GROUPS} 組，"
                        f"目前為 {len(names)} 組。"
                    ),
                )
            )
        seen: set[str] = set()
        for index, raw_name in enumerate(names):
            field_name = f"group_names[{index}]"
            name = self.normalize_name(raw_name)
            if not name:
                errors.append(
                    ValidationError(
                        field=field_name, message=f"第 {index + 1} 個組別名稱不可空白。"
                    )
                )
                continue
            if len(name) > self.MAX_NAME_LENGTH:
                errors.append(
                    ValidationError(
                        field=field_name,
                        message=f"組別名稱「{name}」超過 {self.MAX_NAME_LENGTH} 個字。",
                    )
                )
                continue
            key = name.casefold()
            if key in seen:
                errors.append(
                    ValidationError(field=field_name, message=f"組別名稱「{name}」重複。")
                )
            seen.add(key)
        return errors

    def validate_join_code(self, code: str) -> list[ValidationError]:
        """活動代碼必須是 6 位半形數字。"""
        if _JOIN_CODE_PATTERN.fullmatch(code):
            return []
        shown = code if code else "（空白）"
        return [
            ValidationError(field="join_code", message=f"請輸入 6 位半形數字，目前為「{shown}」。")
        ]

    def validate_nickname(self, nickname: str) -> list[ValidationError]:
        """暱稱去除前後空白後 1～20 字；不檢查是否與他人重複（FR-016）。"""
        name = self.normalize_name(nickname)
        if not name:
            return [ValidationError(field="nickname", message="請輸入暱稱。")]
        if len(name) > self.MAX_NAME_LENGTH:
            return [
                ValidationError(
                    field="nickname", message=f"暱稱不可超過 {self.MAX_NAME_LENGTH} 個字。"
                )
            ]
        return []


def _blank_message(label: int | None, problem: str, single_message: str) -> str:
    """題組為「（2）尚未填寫」這類以子填空編號開頭的說明；單題直接使用 `single_message`。"""
    return single_message if label is None else f"（{label}）{problem}"
