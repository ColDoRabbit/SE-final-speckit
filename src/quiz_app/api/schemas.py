"""HTTP 請求與回應模型（contracts/http-api.md）。欄位名稱與型別完全依 contracts。"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from quiz_app.domain.enums import ActivityStatus, Role

# ---- 請求 ----


class TeacherLoginRequest(BaseModel):
    passcode: str = Field(min_length=1)


class CreateActivityRequest(BaseModel):
    group_names: list[str]
    confirm_end_current: bool = False


class JoinRequest(BaseModel):
    join_code: str
    group_name: str
    nickname: str


# ---- 回應 ----


class SessionResponse(BaseModel):
    token: str
    role: Role


class GroupView(BaseModel):
    group_id: str
    name: str


class ActivityStateView(BaseModel):
    activity_id: str
    join_code: str
    status: ActivityStatus
    version: int


class ActivityView(ActivityStateView):
    created_at: datetime
    groups: list[GroupView]


class CurrentActivityResponse(BaseModel):
    activity: ActivityView | None


class CreateActivityResponse(BaseModel):
    activity: ActivityView


class RosterGroupView(BaseModel):
    group_id: str
    name: str
    online_count: int
    member_nicknames: list[str]


class RosterView(BaseModel):
    activity_id: str
    groups: list[RosterGroupView]


class JoinableGroupsView(BaseModel):
    status: ActivityStatus
    groups: list[GroupView]


class JoinResponse(BaseModel):
    activity: ActivityStateView
    group: GroupView
    nickname: str


class ParticipantView(JoinResponse):
    online: bool


class MeResponse(BaseModel):
    role: Role
    participant: ParticipantView | None
