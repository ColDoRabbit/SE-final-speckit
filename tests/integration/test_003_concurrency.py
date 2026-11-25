"""併發測試：誰最快以伺服器收到的順序判定（tasks T026）。

對應 FR-008、FR-009；AC-003、AC-012；SC-002；research R-23。

以 `httpx.AsyncClient(transport=ASGITransport(app))` 在同一個事件迴圈中以 `asyncio.gather`
同時送出：請求在讀取 body 等 `await` 處交錯，判定本身（同步、不含 `await`）不會被插隊。
"""

from __future__ import annotations

import asyncio
from typing import Any

import httpx
from fastapi import FastAPI
from support.buzz_helpers import async_client, bearer, prepare_activity, submit
from support.guided_notes_builder import single

from quiz_app.domain.enums import Role

GROUP_COUNT = 6
ROUNDS = 20


async def _join(client: httpx.AsyncClient, container: Any, code: str, group: str, name: str) -> str:
    token = str(container.session_store.create(Role.STUDENT).token)
    response = await client.post(
        "/api/join",
        json={"join_code": code, "group_name": group, "nickname": name},
        headers=bearer(token),
    )
    assert response.status_code == 200, response.text
    return token


async def _start(client: httpx.AsyncClient, container: Any) -> None:
    teacher = str(container.session_store.create(Role.TEACHER).token)
    response = await client.post("/api/teacher/buzz/start", headers=bearer(teacher))
    assert response.status_code == 200, response.text


def test_003_ac_003_six_groups_twenty_rounds_one_winner_each(
    app: FastAPI, container: Any, clock: Any
) -> None:
    """SC-002：6 組同時送出同一題、重複 20 輪，每輪恰好一組成功，且所有地方的結果一致。"""
    groups = [f"第{n}組" for n in range(1, GROUP_COUNT + 1)]
    activity = prepare_activity(
        container, clock, [single(n) for n in range(1, ROUNDS + 1)], groups=groups
    )

    async def scenario() -> list[str]:
        async with async_client(app) as client:
            tokens = [
                await _join(client, container, activity.join_code, group, f"代表{i}")
                for i, group in enumerate(groups)
            ]
            await _start(client, container)
            winners: list[str] = []
            for number in range(1, ROUNDS + 1):
                responses = await asyncio.gather(
                    *(
                        submit(client, token, number, [f"{group}的答案"])
                        for token, group in zip(tokens, groups, strict=True)
                    )
                )
                statuses = [r.status_code for r in responses]
                assert statuses.count(200) == 1, (number, statuses)
                rejected = [r.json()["error"]["code"] for r in responses if r.status_code != 200]
                assert rejected == ["QUESTION_ALREADY_TAKEN"] * (GROUP_COUNT - 1)
                winners.append(groups[statuses.index(200)])

            sheets = await asyncio.gather(
                *(client.get("/api/buzz/sheet", headers=bearer(token)) for token in tokens)
            )
            for sheet in sheets:
                shown = [q["winner_group_name"] for q in sheet.json()["questions"]]
                assert shown == winners  # 所有學生畫面一致（AC-003）
            return winners

    winners = asyncio.run(scenario())

    board = container.buzz_repository.find_by_activity(activity.activity_id)
    # 老師總覽的端點在 Phase 6 建立；此處直接以作答總覽驗證與回 200 的組別相同。
    assert [result.winner.group_name for result in board.results()] == winners
    assert [result.winner.sequence for result in board.results()] == list(range(1, ROUNDS + 1))
    assert board.version == ROUNDS + 1


def test_003_ac_012_same_group_members_at_once(app: FastAPI, container: Any, clock: Any) -> None:
    """AC-012：同組 3 名學生同時送出同一題，只採計一筆，其他人收到「本組已搶答成功這一題」。"""
    activity = prepare_activity(container, clock)

    async def scenario() -> list[httpx.Response]:
        async with async_client(app) as client:
            tokens = [
                await _join(client, container, activity.join_code, "第一組", f"成員{i}")
                for i in range(3)
            ]
            await _start(client, container)
            return list(
                await asyncio.gather(
                    *(
                        submit(client, token, 3, [f"成員{i}的答案"])
                        for i, token in enumerate(tokens)
                    )
                )
            )

    responses = asyncio.run(scenario())
    statuses = [r.status_code for r in responses]
    assert statuses.count(200) == 1
    assert sorted(r.json()["error"]["code"] for r in responses if r.status_code != 200) == [
        "ALREADY_SUBMITTED",
        "ALREADY_SUBMITTED",
    ]
    board = container.buzz_repository.find_by_activity(activity.activity_id)
    winner = board.winner_of(3)
    assert winner is not None
    assert winner.nickname == f"成員{statuses.index(200)}"
    assert sum(1 for result in board.results() if result.winner is not None) == 1
