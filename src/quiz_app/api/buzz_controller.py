"""BuzzController — /api/teacher/buzz、/api/buzz（子功能 003；contracts/http-api.md）。

老師端點要求老師身分、學生端點要求學生身分：RoleGuard 在每次請求檢查，未授權時回 401／403，
回應不含任何作答資料（憲章原則 IV）。所有端點都是 `async def` 並直接呼叫同步的服務方法，
讓判定在事件迴圈中不可分割（research R-23）。
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from quiz_app.api.deps import StudentSession, TeacherSession, get_container
from quiz_app.api.schemas import (
    BuzzActivityResponse,
    BuzzBoardResponse,
    BuzzResultResponse,
    BuzzSheetResponse,
    SubmitAnswerRequest,
    SubmitAnswerResponse,
    activity_state_view,
)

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


@router.get("/api/teacher/buzz/board", response_model=BuzzBoardResponse)
async def get_board(session: TeacherSession, request: Request) -> BuzzBoardResponse:
    """老師的作答總覽：每題搶到的組別、送出者與答案（FR-014、FR-016；AC-020、AC-021、AC-024）。"""
    board = get_container(request).buzz_service.get_board(session)
    return BuzzBoardResponse.model_validate({"board": board})


@router.get("/api/buzz/sheet", response_model=BuzzSheetResponse)
async def get_sheet(session: StudentSession, request: Request) -> BuzzSheetResponse:
    """學生的作答表：各題狀態與本組名稱，不含任何答案（FR-013；AC-016、AC-022、AC-023）。"""
    sheet = get_container(request).buzz_service.get_sheet(session)
    return BuzzSheetResponse.model_validate(sheet)


@router.post("/api/buzz/answers", response_model=SubmitAnswerResponse)
async def submit_answer(
    body: SubmitAnswerRequest, session: StudentSession, request: Request
) -> SubmitAnswerResponse:
    """代表所屬組別送出答案（FR-005 ~ FR-011）。

    直接呼叫同步的 `submit`，判定與寫入之間沒有 `await`（research R-23）。不論是否搶答成功，
    成功回應都是 `SUBMITTED`（research R-37）。
    """
    container = get_container(request)
    submission = container.buzz_service.submit(session, body.question_number, body.answers)
    board = container.buzz_repository.find_by_activity(submission.activity_id)
    # 組別專屬的版本：回應不因是否搶答成功或其他組的作答而不同（FR-011；research R-37）
    version = board.group_version(submission.group_id) if board is not None else 0
    return SubmitAnswerResponse(
        question_number=submission.question_number, status="SUBMITTED", version=version
    )


@router.get("/api/buzz/results", response_model=BuzzResultResponse)
async def get_results(session: StudentSession, request: Request) -> BuzzResultResponse:
    """搶答結束後的結果：每題搶到的組別與答案（FR-015；AC-005、AC-007、AC-026）。"""
    result = get_container(request).buzz_service.get_results(session)
    return BuzzResultResponse.model_validate(result)
