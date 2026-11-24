"""SC-001：50 題（含 10 個題組）的學習單，伺服器端匯入在 1 秒內完成、解析在 50 毫秒內完成。

以假 gateway 量測系統自身的處理時間；真實 Google 的 10 秒目標在 quickstart 手動驗證。
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from support.guided_notes_builder import build_guided_notes, group, single

from quiz_app.services.guided_notes_parser import GuidedNotesParser

FIFTY = [group(n, 3) for n in range(1, 11)] + [single(n) for n in range(11, 51)]


def test_sc_001_parse_fifty_questions_under_50ms() -> None:
    grid = build_guided_notes(FIFTY).grid
    parser = GuidedNotesParser()
    parser.parse(grid)  # 暖機
    started = time.perf_counter()
    questions = parser.parse(grid)
    elapsed = time.perf_counter() - started
    assert len(questions) == 50
    assert elapsed < 0.05, f"解析耗時 {elapsed * 1000:.1f} 毫秒"


def test_sc_001_import_fifty_questions_under_one_second(
    seed_activity: Callable[..., Any],
    teacher_token: str,
    import_questions: Any,
    fake_gateway: Any,
) -> None:
    seed_activity(["第一組", "第二組"])
    fake_gateway.use_grid(build_guided_notes(FIFTY).grid)
    started = time.perf_counter()
    response = import_questions(teacher_token)
    elapsed = time.perf_counter() - started
    assert response.status_code == 200
    assert response.json()["question_set"]["total"] == 50
    assert elapsed < 1.0, f"匯入耗時 {elapsed:.2f} 秒"
