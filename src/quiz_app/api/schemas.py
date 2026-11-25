"""HTTP 請求與回應模型（contracts/http-api.md）。欄位名稱與型別完全依 contracts。"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from quiz_app.domain.enums import ActivityStatus, Role
from quiz_app.domain.models import Activity, Group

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


class ImportQuestionsRequest(BaseModel):
    """子功能 002：匯入題目（FR-004）。網址內容由 SheetUrl.parse 驗證。"""

    sheet_url: str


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
    results_available: bool  # 子功能 003：已結束且曾開始搶答（FR-004）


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


# ---- 子功能 002：題目清單（specs/002-guided-notes-import/contracts/http-api.md） ----


class SheetSourceView(BaseModel):
    url: str
    spreadsheet_title: str
    worksheet_title: str


class QuestionSummaryView(BaseModel):
    number: int
    kind: Literal["SINGLE", "GROUP"]
    blank_count: int
    uses_fallback: bool


class QuestionSetView(BaseModel):
    """題目清單摘要；不含任何填空位置與題目敘述（FR-015、FR-018）。"""

    activity_id: str
    source: SheetSourceView
    imported_at: datetime
    writable: bool
    service_account_email: str | None
    total: int
    missing_numbers: list[int]
    questions: list[QuestionSummaryView]


class QuestionSetResponse(BaseModel):
    question_set: QuestionSetView | None


# ---- 子功能 003：搶答（specs/003-buzz-realtime-sync/contracts/http-api.md） ----


class BuzzActivityResponse(BaseModel):
    """開始與結束搶答的回應：活動的狀態快照。"""

    activity: ActivityStateView


def activity_state_view(activity: Activity) -> ActivityStateView:
    """活動的狀態快照（與 activity.state_changed 的 payload 欄位相同）。"""
    return ActivityStateView(
        activity_id=activity.activity_id,
        join_code=activity.join_code,
        status=activity.status,
        version=activity.version,
        results_available=activity.results_available(),
    )


def group_view(group: Group) -> GroupView:
    return GroupView(group_id=group.group_id, name=group.name)
