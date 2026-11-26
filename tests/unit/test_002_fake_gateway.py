"""測試用假 gateway 的行為（research R-14）：其他測試依賴它，因此本身也要驗證。"""

from __future__ import annotations

import asyncio

import pytest
from support.fake_guided_notes_gateway import FakeGuidedNotesGateway
from support.guided_notes_builder import build_guided_notes, single

from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.questions import CellPosition, CellWrite, SheetUrl

SHEET_ID = "1FakeSpreadsheetId0123456789abcdefghijklmnop"


def _gateway() -> FakeGuidedNotesGateway:
    one = build_guided_notes([single(1)]).grid
    two = build_guided_notes([single(1), single(2)]).grid
    return FakeGuidedNotesGateway([(0, "第一章", one), (987, "第二章", two)])


def _fetch(gateway: FakeGuidedNotesGateway, gid: int | None) -> object:
    return asyncio.run(gateway.fetch_worksheet(SheetUrl("u", SHEET_ID, gid)))


def test_selects_worksheet_by_gid_or_first() -> None:
    gateway = _gateway()
    assert _fetch(gateway, 987).source.worksheet_title == "第二章"  # type: ignore[attr-defined]
    assert _fetch(gateway, None).source.worksheet_title == "第一章"  # type: ignore[attr-defined]
    assert gateway.fetch_count == 2


def test_unknown_gid_and_configured_failure() -> None:
    gateway = _gateway()
    with pytest.raises(DomainError) as caught:
        _fetch(gateway, 5)
    assert caught.value.code is ErrorCode.WORKSHEET_NOT_FOUND
    gateway.fail_with = ErrorCode.SHEET_UNAVAILABLE
    with pytest.raises(DomainError) as caught:
        _fetch(gateway, None)
    assert caught.value.code is ErrorCode.SHEET_UNAVAILABLE


def test_write_cells_is_recorded() -> None:
    gateway = _gateway()
    snapshot = _fetch(gateway, None)
    writes = [CellWrite(CellPosition(5, 4), "答案")]
    asyncio.run(gateway.write_cells(snapshot.source, writes))  # type: ignore[attr-defined]
    assert gateway.write_count == 1
    assert gateway.writes == [(snapshot.source, writes)]  # type: ignore[attr-defined]


def test_write_failure_is_counted_without_recording_writes() -> None:
    gateway = _gateway()
    snapshot = _fetch(gateway, None)
    writes = [CellWrite(CellPosition(5, 4), "答案")]
    gateway.write_fail_with = ErrorCode.SHEET_UNAVAILABLE

    with pytest.raises(DomainError) as caught:
        asyncio.run(gateway.write_cells(snapshot.source, writes))  # type: ignore[attr-defined]

    assert caught.value.code is ErrorCode.SHEET_UNAVAILABLE
    assert gateway.write_count == 1
    assert gateway.writes == []
