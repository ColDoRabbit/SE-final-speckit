"""使用者輸入的業務規則驗證（FR-005、FR-006、FR-016；憲章原則 I）。"""

from __future__ import annotations

import re

from quiz_app.domain.errors import ValidationError

_JOIN_CODE_PATTERN = re.compile(r"[0-9]{6}")


class InputValidator:
    """驗證組別名稱、活動代碼與暱稱；所有方法回傳繁體中文的錯誤清單。"""

    MIN_GROUPS: int = 2
    MAX_GROUPS: int = 20
    MAX_NAME_LENGTH: int = 20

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
