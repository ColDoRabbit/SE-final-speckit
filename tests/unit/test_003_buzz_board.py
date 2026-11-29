"""BuzzBoard 單元測試（tasks T006）。

對應 FR-008 ~ FR-010、FR-012 ~ FR-015、FR-017；data-model；research R-25、R-27。
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from support.buzz_helpers import find_status_leaks

from quiz_app.domain.buzz import (
    BlankAnswer,
    BuzzBoard,
    BuzzGroup,
    BuzzQuestion,
    QuestionResult,
    Submission,
)
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.questions import QuestionKind

RECEIVED = datetime(2026, 11, 25, 8, 31, 2, tzinfo=UTC)
GROUPS = {"g1": "第一組", "g2": "第二組", "g3": "第三組"}


def _board() -> BuzzBoard:
    return BuzzBoard(
        activity_id="a1",
        questions=[
            BuzzQuestion(1, QuestionKind.GROUP, [1, 2]),
            BuzzQuestion(2, QuestionKind.SINGLE, [None]),
            BuzzQuestion(3, QuestionKind.SINGLE, [None]),
        ],
        groups=[BuzzGroup(group_id, name) for group_id, name in GROUPS.items()],
    )


def _submission(
    board: BuzzBoard, number: int, group_id: str, texts: list[str], nickname: str = "小明"
) -> Submission:
    labels = board.question(number).blank_labels
    return Submission(
        submission_id=f"s-{number}-{group_id}",
        activity_id=board.activity_id,
        question_number=number,
        group_id=group_id,
        group_name=GROUPS[group_id],
        session_token=f"token-{group_id}-{nickname}",
        nickname=nickname,
        answers=[BlankAnswer(label, text) for label, text in zip(labels, texts, strict=True)],
        received_at=RECEIVED + timedelta(seconds=board.next_sequence()),
        sequence=board.next_sequence(),
    )


def test_003_question_lookup() -> None:
    board = _board()
    assert board.version == 1
    assert board.question(1).blank_labels == [1, 2]
    with pytest.raises(DomainError) as caught:
        board.question(9)
    assert caught.value.code == ErrorCode.QUESTION_NOT_FOUND
    assert caught.value.details[0].field == "question_number"


def test_003_first_submission_wins_and_bumps_version() -> None:
    board = _board()
    assert board.next_sequence() == 1
    saved = board.record(_submission(board, 1, "g1", ["葉綠體", "二氧化碳"]))
    assert board.winner_of(1) is saved
    assert board.version == 2
    assert board.next_sequence() == 2
    assert board.winner_of(2) is None


def test_003_same_group_again_is_already_submitted() -> None:
    """FR-009、AC-012、AC-017：同組再送被拒，原答案與 version 不變。"""
    board = _board()
    first = board.record(_submission(board, 2, "g1", ["第一次"], nickname="小明"))
    with pytest.raises(DomainError) as caught:
        board.record(_submission(board, 2, "g1", ["第二次"], nickname="小華"))
    assert caught.value.code == ErrorCode.ALREADY_SUBMITTED
    assert board.winner_of(2) is first
    assert board.version == 2
    assert board.next_sequence() == 2


def test_003_other_group_is_saved_after_the_winner() -> None:
    """FR-010、AC-029（research R-37）：其他組照常保存並排在後面，不改變搶答成功的組。"""
    board = _board()
    first = board.record(_submission(board, 2, "g1", ["光合作用"]))
    second = board.record(_submission(board, 2, "g2", ["呼吸作用"]))
    assert board.winner_of(2) is first
    assert board.submissions_of(2) == [first, second]
    assert [s.sequence for s in board.submissions_of(2)] == [1, 2]
    assert board.version == 3
    assert board.next_sequence() == 3


def test_003_winner_never_changes_after_later_submissions() -> None:
    """FR-008：第一筆一經判定，之後任何組送出都不改變。"""
    board = _board()
    winner = board.record(_submission(board, 3, "g3", ["A"]))
    board.record(_submission(board, 3, "g1", ["B"]))
    board.record(_submission(board, 3, "g2", ["C"]))
    assert board.winner_of(3) is winner
    assert [s.group_id for s in board.submissions_of(3)] == ["g3", "g1", "g2"]
    assert board.submissions_of(1) == []


def test_003_group_version_only_changes_with_own_submissions() -> None:
    """research R-37：學生的版本號不透露其他組的作答次數。"""
    board = _board()
    assert [board.group_version(g) for g in GROUPS] == [1, 1, 1]
    board.record(_submission(board, 1, "g2", ["X", "Y"]))
    board.record(_submission(board, 2, "g2", ["Z"]))
    assert board.group_version("g1") == 1
    assert board.group_version("g2") == 3
    board.record(_submission(board, 2, "g1", ["W"]))
    assert board.group_version("g1") == 2
    assert board.group_version("g2") == 3
    assert board.group_version("g3") == 1


def test_003_record_rejects_unknown_question() -> None:
    board = _board()
    submission = _submission(board, 2, "g1", ["x"])
    unknown = Submission(**{**submission.__dict__, "question_number": 9})
    with pytest.raises(DomainError) as caught:
        board.record(unknown)
    assert caught.value.code == ErrorCode.QUESTION_NOT_FOUND
    assert board.version == 1


def test_003_progress_payload_is_a_whitelist_without_answers() -> None:
    """FR-012、FR-013、research R-25：學生用內容的鍵完全固定。

    不含答案、題型、組別 id、暱稱與 session。
    """
    board = _board()
    board.record(_submission(board, 1, "g2", ["MARKER-A", "MARKER-B"], nickname="小華"))
    payload = board.to_progress_payload("g2")
    assert set(payload) == {"activity_id", "version", "questions"}
    assert payload["activity_id"] == "a1"
    assert payload["version"] == 2
    questions = payload["questions"]
    assert isinstance(questions, list)
    for row in questions:
        assert set(row) == {"number", "blank_labels", "submitted"}
    assert questions[0] == {"number": 1, "blank_labels": [1, 2], "submitted": True}
    assert questions[1] == {"number": 2, "blank_labels": [None], "submitted": False}
    text = repr(payload)
    for secret in ("MARKER", "小華", "token-", "g2", "GROUP", "SINGLE"):
        assert secret not in text


def test_003_progress_payload_only_describes_the_given_group() -> None:
    """FR-012、FR-013（2026-11-29，research R-37）：其他組的作答不影響本組的內容與版本號。"""
    board = _board()
    before = board.to_progress_payload("g1")
    board.record(_submission(board, 1, "g2", ["X", "Y"]))
    board.record(_submission(board, 2, "g3", ["Z"]))
    assert board.to_progress_payload("g1") == before
    own = board.to_progress_payload("g2")
    assert [row["submitted"] for row in own["questions"]] == [True, False, False]
    for group_id, name in GROUPS.items():
        others = [other for other in GROUPS.values() if other != name]
        assert find_status_leaks(board.to_progress_payload(group_id), others) == []


def test_003_board_payload_for_teacher() -> None:
    """FR-014、AC-021：老師用內容含所有組別（含未搶到題目者）與每題搶答成功的作答。"""
    board = _board()
    board.record(_submission(board, 1, "g1", ["葉綠體", "二氧化碳"]))
    payload = board.to_board_payload()
    assert set(payload) == {"activity_id", "version", "groups", "questions"}
    assert payload["groups"] == [
        {"group_id": "g1", "name": "第一組"},
        {"group_id": "g2", "name": "第二組"},
        {"group_id": "g3", "name": "第三組"},
    ]
    questions = payload["questions"]
    assert isinstance(questions, list)
    for row in questions:
        assert set(row) == {
            "number",
            "kind",
            "blank_labels",
            "taken",
            "winner_group_name",
            "winner",
            "submissions",
        }
    assert questions[0]["kind"] == "GROUP"
    assert questions[0]["winner"] == {
        "group_id": "g1",
        "group_name": "第一組",
        "nickname": "小明",
        "answers": [{"label": 1, "text": "葉綠體"}, {"label": 2, "text": "二氧化碳"}],
        "received_at": "2026-11-25T08:31:03Z",
        "sequence": 1,
    }
    assert questions[0]["submissions"] == [{**questions[0]["winner"], "is_winner": True}]
    assert questions[1]["winner"] is None
    assert questions[1]["taken"] is False
    assert questions[1]["submissions"] == []
    assert "token-" not in repr(payload)


def test_003_board_payload_lists_every_submission_in_received_order() -> None:
    """FR-014、AC-030：每題依收到順序列出所有作答，只有第一筆是搶答成功。"""
    board = _board()
    board.record(_submission(board, 2, "g2", ["乙"], nickname="小華"))
    board.record(_submission(board, 2, "g1", ["甲"], nickname="小明"))
    board.record(_submission(board, 2, "g3", ["丙"], nickname="小英"))
    row = board.to_board_payload()["questions"][1]
    entries = row["submissions"]
    assert [e["group_name"] for e in entries] == ["第二組", "第一組", "第三組"]
    assert [e["sequence"] for e in entries] == [1, 2, 3]
    assert [e["is_winner"] for e in entries] == [True, False, False]
    assert row["winner_group_name"] == "第二組"
    assert row["winner"] == {k: v for k, v in entries[0].items() if k != "is_winner"}


def test_003_results_follow_question_order() -> None:
    """FR-015、research R-27：每題一筆結果，未被搶答者 winner 為 None。"""
    board = _board()
    board.record(_submission(board, 3, "g3", ["細胞膜"]))
    board.record(_submission(board, 1, "g1", ["葉綠體", "二氧化碳"]))
    results = board.results()
    assert [r.question.number for r in results] == [1, 2, 3]
    assert all(isinstance(r, QuestionResult) for r in results)
    assert results[0].winner is not None and results[0].winner.group_name == "第一組"
    assert results[1].winner is None
    assert results[2].winner is not None and results[2].winner.sequence == 1


def test_003_result_payload_matches_contract() -> None:
    board = _board()
    board.record(_submission(board, 1, "g1", ["葉綠體", "二氧化碳"]))
    payload = board.to_result_payload()
    assert payload == {
        "activity_id": "a1",
        "questions": [
            {
                "number": 1,
                "kind": "GROUP",
                "winner_group_name": "第一組",
                "answers": [{"label": 1, "text": "葉綠體"}, {"label": 2, "text": "二氧化碳"}],
            },
            {"number": 2, "kind": "SINGLE", "winner_group_name": None, "answers": None},
            {"number": 3, "kind": "SINGLE", "winner_group_name": None, "answers": None},
        ],
    }
    assert "token-" not in repr(payload)
    assert "小明" not in repr(payload)


def test_003_results_only_contain_the_winner() -> None:
    """FR-015、AC-031：未搶答成功的作答不出現在結果中。"""
    board = _board()
    board.record(_submission(board, 2, "g1", ["WINNER-MARKER"]))
    board.record(_submission(board, 2, "g2", ["LOSER-MARKER"]))
    results = board.results()
    assert results[1].winner is not None and results[1].winner.group_id == "g1"
    payload = repr(board.to_result_payload())
    assert "WINNER-MARKER" in payload
    assert "LOSER-MARKER" not in payload
    assert "第二組" not in payload
