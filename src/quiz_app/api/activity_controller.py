"""ActivityController — /api/teacher（FR-003、FR-014；contracts/http-api.md）。

所有端點都要求老師身分；非老師由 RoleGuard 回 403，回應不含任何管理資料。
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from quiz_app.api.deps import TeacherSession, get_container
from quiz_app.api.schemas import (
    ActivityView,
    CreateActivityRequest,
    CreateActivityResponse,
    CurrentActivityResponse,
    GroupView,
    RosterGroupView,
    RosterView,
)
from quiz_app.domain.models import Activity

router = APIRouter(prefix="/api/teacher", tags=["teacher"])


def to_activity_view(activity: Activity) -> ActivityView:
    return ActivityView(
        activity_id=activity.activity_id,
        join_code=activity.join_code,
        status=activity.status,
        version=activity.version,
        results_available=activity.results_available(),
        created_at=activity.created_at,
        groups=[GroupView(group_id=g.group_id, name=g.name) for g in activity.groups],
    )


@router.get("/activity", response_model=CurrentActivityResponse)
async def get_current_activity(
    session: TeacherSession, request: Request
) -> CurrentActivityResponse:
    """目前未結束的活動；沒有時回傳 null（FR-003）。"""
    activity = get_container(request).activity_service.get_current_activity(session)
    return CurrentActivityResponse(activity=to_activity_view(activity) if activity else None)


@router.post("/activities", status_code=201, response_model=CreateActivityResponse)
async def create_activity(
    body: CreateActivityRequest, session: TeacherSession, request: Request
) -> CreateActivityResponse:
    """建立活動；已有未結束活動時需 confirm_end_current=true（AC-027、AC-029）。"""
    activity = get_container(request).activity_service.create_activity(
        session, body.group_names, body.confirm_end_current
    )
    return CreateActivityResponse(activity=to_activity_view(activity))


@router.get("/activities/{activity_id}/roster", response_model=RosterView)
async def get_roster(activity_id: str, session: TeacherSession, request: Request) -> RosterView:
    """組別、在線人數與暱稱；內容與 roster.updated 推播相同（FR-010、FR-011）。"""
    entries = get_container(request).activity_service.get_roster(session, activity_id)
    return RosterView(
        activity_id=activity_id,
        groups=[RosterGroupView.model_validate(entry.to_payload()) for entry in entries],
    )
