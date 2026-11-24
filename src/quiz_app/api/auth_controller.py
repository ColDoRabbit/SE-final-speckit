"""AuthController — /api/sessions（FR-001、FR-002、FR-019；contracts/http-api.md）。"""

from __future__ import annotations

from fastapi import APIRouter, Request

from quiz_app.api.deps import CurrentSession, get_container
from quiz_app.api.schemas import (
    MeResponse,
    ParticipantView,
    SessionResponse,
    TeacherLoginRequest,
    activity_state_view,
    group_view,
)

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.post("/teacher", status_code=201, response_model=SessionResponse)
async def enter_as_teacher(body: TeacherLoginRequest, request: Request) -> SessionResponse:
    """以老師通行碼進入；成功回傳本分頁的 token。"""
    session = get_container(request).auth_service.enter_as_teacher(body.passcode)
    return SessionResponse(token=session.token, role=session.role)


@router.post("/student", status_code=201, response_model=SessionResponse)
async def enter_as_student(request: Request) -> SessionResponse:
    """以學生身分進入；每個分頁各自一個 token（FR-019）。"""
    session = get_container(request).auth_service.enter_as_student()
    return SessionResponse(token=session.token, role=session.role)


@router.get("/me", response_model=MeResponse)
async def get_me(session: CurrentSession, request: Request) -> MeResponse:
    """分頁重新整理後還原畫面：回傳角色與目前的參與狀態（FR-019）。"""
    container = get_container(request)
    participant = container.membership_service.get_participant(session)
    if participant is None:
        return MeResponse(role=session.role, participant=None)
    activity = container.activity_repository.find_activity_by_id(participant.activity_id)
    if activity is None:
        return MeResponse(role=session.role, participant=None)
    group = next((g for g in activity.groups if g.group_id == participant.group_id), None)
    if group is None:
        return MeResponse(role=session.role, participant=None)
    # 已結束活動的學生不再計入任何組別（FR-022）。
    online = activity.is_joinable() and participant.is_online(
        container.clock.monotonic(), container.membership_service.PRESENCE_TIMEOUT_SECONDS
    )
    return MeResponse(
        role=session.role,
        participant=ParticipantView(
            activity=activity_state_view(activity),
            group=group_view(group),
            nickname=participant.nickname,
            online=online,
        ),
    )
