"""BuzzController — /api/teacher/buzz、/api/buzz（子功能 003；contracts/http-api.md）。

老師端點要求老師身分、學生端點要求學生身分：RoleGuard 在每次請求檢查，未授權時回 401／403，
回應不含任何作答資料（憲章原則 IV）。所有端點都是 `async def` 並直接呼叫同步的服務方法，
讓判定在事件迴圈中不可分割（research R-23）。
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from quiz_app.api.deps import TeacherSession, get_container
from quiz_app.api.schemas import BuzzActivityResponse, activity_state_view

router = APIRouter(tags=["buzz"])


@router.post("/api/teacher/buzz/start", response_model=BuzzActivityResponse)
async def start_buzz(session: TeacherSession, request: Request) -> BuzzActivityResponse:
    """開始搶答：準備中且已匯入題目的活動進入進行中（FR-001；AC-001、AC-008、AC-009）。"""
    activity = get_container(request).activity_service.start_buzz(session)
    return BuzzActivityResponse(activity=activity_state_view(activity))


@router.post("/api/teacher/buzz/end", response_model=BuzzActivityResponse)
async def end_buzz(session: TeacherSession, request: Request) -> BuzzActivityResponse:
    """結束搶答：進行中的活動進入已結束（FR-002；AC-006）。確認對話框在前端（AC-010）。"""
    activity = get_container(request).activity_service.end_buzz(session)
    return BuzzActivityResponse(activity=activity_state_view(activity))
