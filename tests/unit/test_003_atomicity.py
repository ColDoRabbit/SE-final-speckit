"""不可分割性測試（FR-008；research R-23；tasks T024）。

單一事件迴圈中，同步且不含 `await` 的方法不會被其他請求插隊；端點必須是 `async def`，
否則 FastAPI 會把它丟到執行緒池，多個執行緒同時修改記憶體狀態就不再安全。
"""

from __future__ import annotations

import ast
import inspect
import textwrap

from quiz_app.api import buzz_controller
from quiz_app.domain.buzz import BuzzBoard
from quiz_app.services.buzz_service import BuzzService
from quiz_app.services.input_validator import InputValidator


def test_003_judging_path_is_synchronous() -> None:
    for method in (BuzzService.submit, BuzzBoard.record, InputValidator.validate_answers):
        assert not inspect.iscoroutinefunction(method), method.__qualname__


def test_003_judging_path_has_no_await() -> None:
    """以語法樹檢查（說明文字中的「await」不算）。"""
    for method in (BuzzService.submit, BuzzBoard.record, InputValidator.validate_answers):
        tree = ast.parse(textwrap.dedent(inspect.getsource(method)))
        awaits = [node for node in ast.walk(tree) if isinstance(node, ast.Await)]
        assert awaits == [], method.__qualname__


def test_003_buzz_endpoints_run_on_the_event_loop() -> None:
    for endpoint in (
        buzz_controller.submit_answer,
        buzz_controller.get_sheet,
        buzz_controller.start_buzz,
        buzz_controller.end_buzz,
    ):
        assert inspect.iscoroutinefunction(endpoint), endpoint.__name__
