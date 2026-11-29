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


class SubmitAnswerRequest(BaseModel):
    """學生送出一題答案；不接受任何時間欄位，先後一律以伺服器收到的順序判定（research R-23）。"""

    question_number: int
    answers: list[str]


class SubmitAnswerResponse(BaseModel):
    """送出成功的回應：不回傳答案，也不區分是否搶答成功（spec FR-011；research R-25、R-37）。

    `version` 為送出者組別的版本（`BuzzBoard.group_version`）。
    """

    question_number: int
    status: Literal["SUBMITTED"]
    version: int


class BuzzProgressQuestionView(BaseModel):
    """學生可見的一題：只有題號、子填空編號與本組是否已送出（research R-25、R-37）。

    不含其他組是否作答、是否已被搶答或由哪一組搶到。
    """

    number: int
    blank_labels: list[int | None]
    submitted: bool


class BlankAnswerView(BaseModel):
    label: int | None
    text: str


class BuzzWinnerView(BaseModel):
    """搶答成功的作答（只給老師）；不含送出者的 session。"""

    group_id: str
    group_name: str
    nickname: str
    answers: list[BlankAnswerView]
    received_at: str
    sequence: int


class BuzzSubmissionView(BuzzWinnerView):
    """老師總覽中的一筆作答，依收到順序排列；第一筆 `is_winner` 為 true（research R-37）。"""

    is_winner: bool


class BuzzBoardQuestionView(BaseModel):
    number: int
    kind: Literal["SINGLE", "GROUP"]
    blank_labels: list[int | None]
    taken: bool
    winner_group_name: str | None
    winner: BuzzWinnerView | None
    submissions: list[BuzzSubmissionView]


class BuzzBoardView(BaseModel):
    """老師的作答總覽：`buzz.board` 推播的內容，另加活動的狀態快照。"""

    activity: ActivityStateView
    activity_id: str
    version: int
    groups: list[GroupView]
    questions: list[BuzzBoardQuestionView]


class BuzzBoardResponse(BaseModel):
    board: BuzzBoardView | None


class QuestionResultView(BaseModel):
    """搶答結果的一題：搶到的組別與答案；沒有組別搶答時兩者皆為 null。不含暱稱與 session。"""

    number: int
    kind: Literal["SINGLE", "GROUP"]
    winner_group_name: str | None
    answers: list[BlankAnswerView] | None


class BuzzResultResponse(BaseModel):
    """搶答結果（BuzzResultView，FR-015）；004 的結果檢視與匯出沿用同一份資料（research R-27）。"""

    activity_id: str
    questions: list[QuestionResultView]


class BuzzSheetResponse(BaseModel):
    """學生的作答表（BuzzProgressView）：與 `buzz.progress` 相同，另含活動階段與本組名稱。"""

    activity_id: str
    version: int
    status: ActivityStatus
    own_group_name: str
    questions: list[BuzzProgressQuestionView]


# ---- 子功能 004：匯出搶答結果（specs/004-export-buzz-results/contracts/http-api.md） ----


class ExportSummaryView(BaseModel):
    activity_id: str
    spreadsheet_title: str
    worksheet_title: str
    written_question_count: int
    written_cell_count: int


class ExportSummaryResponse(BaseModel):
    summary: ExportSummaryView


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
