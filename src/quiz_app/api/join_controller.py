"""JoinController — /api/activities/{code}/groups、/api/join、/api/leave。

對應 FR-006 ~ FR-008、FR-021。三個端點都只允許學生；老師 token 回 403（contracts/http-api.md）。
"""

from __future__ import annotations

from fastapi import APIRouter, Request, Response

from quiz_app.api.deps import StudentSession, get_container
from quiz_app.api.schemas import (
    JoinableGroupsView,
    JoinRequest,
    JoinResponse,
    activity_state_view,
    group_view,
)
from quiz_app.domain.errors import DomainError, ErrorCode

router = APIRouter(prefix="/api", tags=["join"])


@router.get("/activities/{join_code}/groups", response_model=JoinableGroupsView)
async def list_joinable_groups(
    join_code: str, session: StudentSession, request: Request
) -> JoinableGroupsView:
    """輸入活動代碼後取得可選組別（FR-006、FR-007）。"""
    activity = get_container(request).membership_service.get_joinable_activity(join_code)
    return JoinableGroupsView(
        status=activity.status, groups=[group_view(g) for g in activity.groups]
    )


@router.post("/join", response_model=JoinResponse)
async def join(body: JoinRequest, session: StudentSession, request: Request) -> JoinResponse:
    """加入組別；錯誤依 contracts 的 7 步驟順序回傳。"""
    container = get_container(request)
    participant = container.membership_service.join_group(
        session, body.join_code, body.group_name, body.nickname
    )
    activity = container.activity_repository.find_activity_by_id(participant.activity_id)
    group = (
        next((g for g in activity.groups if g.group_id == participant.group_id), None)
        if activity is not None
        else None
    )
    if activity is None or group is None:
        raise DomainError.of(ErrorCode.INTERNAL_ERROR)
    return JoinResponse(
        activity=activity_state_view(activity),
        group=group_view(group),
        nickname=participant.nickname,
    )


@router.post("/leave", status_code=204, response_class=Response)
async def leave(session: StudentSession, request: Request) -> Response:
    """按下「離開活動」；可重複呼叫（FR-021）。"""
    get_container(request).membership_service.leave(session)
    return Response(status_code=204)
