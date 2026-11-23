"""InputValidator 單元測試（FR-005、FR-006、FR-016）。"""

from __future__ import annotations

from quiz_app.services.input_validator import InputValidator


def _fields(errors: list) -> list[str]:  # type: ignore[type-arg]
    return [error.field for error in errors]


validator = InputValidator()


# ---- 組別（FR-005）----


def test_three_group_names_are_valid() -> None:
    assert validator.validate_group_names(["第一組", "第二組", "第三組"]) == []


def test_two_and_twenty_groups_are_valid_boundaries() -> None:
    assert validator.validate_group_names(["甲", "乙"]) == []
    assert validator.validate_group_names([f"G{i}" for i in range(20)]) == []


def test_one_group_is_rejected() -> None:
    errors = validator.validate_group_names(["只有一組"])
    assert _fields(errors) == ["group_names"]
    assert "2" in errors[0].message


def test_twenty_one_groups_are_rejected() -> None:
    errors = validator.validate_group_names([f"G{i}" for i in range(21)])
    assert _fields(errors) == ["group_names"]


def test_twenty_character_name_is_valid_but_twenty_one_is_not() -> None:
    assert validator.validate_group_names(["一" * 20, "乙"]) == []
    errors = validator.validate_group_names(["一" * 21, "乙"])
    assert _fields(errors) == ["group_names[0]"]


def test_whitespace_only_name_is_rejected() -> None:
    errors = validator.validate_group_names(["   ", "乙"])
    assert _fields(errors) == ["group_names[0]"]


def test_name_is_normalized_by_trimming() -> None:
    assert validator.normalize_name(" 第一組 ") == "第一組"
    assert validator.validate_group_names([" 第一組 ", "第二組"]) == []


def test_case_insensitive_duplicate_is_rejected() -> None:
    errors = validator.validate_group_names(["Team A", "team a"])
    assert _fields(errors) == ["group_names[1]"]
    assert "重複" in errors[0].message


# ---- 活動代碼（FR-006）----


def test_six_digit_join_code_is_valid() -> None:
    assert validator.validate_join_code("042917") == []


def test_five_digits_and_letters_are_rejected() -> None:
    assert _fields(validator.validate_join_code("42917")) == ["join_code"]
    assert _fields(validator.validate_join_code("abcdef")) == ["join_code"]


# ---- 暱稱（FR-016）----


def test_nickname_is_valid() -> None:
    assert validator.validate_nickname("小明") == []


def test_empty_nickname_is_rejected() -> None:
    errors = validator.validate_nickname("")
    assert _fields(errors) == ["nickname"]
    assert errors[0].message == "請輸入暱稱。"


def test_nickname_length_boundaries() -> None:
    assert validator.validate_nickname("暱" * 20) == []
    errors = validator.validate_nickname("暱" * 21)
    assert _fields(errors) == ["nickname"]
    assert errors[0].message == "暱稱不可超過 20 個字。"


def test_duplicate_nickname_is_not_checked() -> None:
    # 驗證器只看單一暱稱，不會因為其他學生同名而產生錯誤（FR-016、AC-028）。
    assert validator.validate_nickname("小明") == []
    assert validator.validate_nickname("小明") == []
