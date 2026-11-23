"""以 pytest 執行前端 `node --test` 測試。

讓 `python -m pytest` 成為唯一的測試指令（憲章原則 III「單一、已文件化的指令」）。
"""

from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

FRONTEND_TEST_DIR = Path(__file__).resolve().parent
REPO_ROOT = FRONTEND_TEST_DIR.parents[1]
MIN_NODE_VERSION: tuple[int, int] = (22, 12)
NODE_MISSING_MESSAGE = "找不到 Node.js 22.12 以上版本，無法執行前端測試。請安裝 Node.js 後再執行。"


def _node_version(node: str) -> tuple[int, int] | None:
    """回傳 Node.js 的 (major, minor)；無法判讀時回傳 None。"""
    result = subprocess.run([node, "--version"], capture_output=True, text=True, check=False)
    match = re.match(r"v(\d+)\.(\d+)", result.stdout.strip())
    if match is None:
        return None
    return int(match.group(1)), int(match.group(2))


def test_frontend_node_suite() -> None:
    """執行 tests/frontend/*.test.mjs；任何一個失敗就讓本測試失敗並附上 node 的輸出。"""
    node = shutil.which("node")
    if node is None:
        pytest.fail(NODE_MISSING_MESSAGE)
    version = _node_version(node)
    if version is None or version < MIN_NODE_VERSION:
        pytest.fail(f"{NODE_MISSING_MESSAGE}（偵測到的版本：{version}）")

    test_files = sorted(FRONTEND_TEST_DIR.glob("*.test.mjs"))
    if not test_files:
        pytest.skip("尚無前端測試")

    result = subprocess.run(
        [node, "--test", *(str(path) for path in test_files)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=REPO_ROOT,
        check=False,
    )
    if result.returncode != 0:
        pytest.fail(
            f"前端測試失敗（node 結束代碼 {result.returncode}）：\n{result.stdout}\n{result.stderr}"
        )
