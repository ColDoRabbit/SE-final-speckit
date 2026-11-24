"""QuestionController — /api/teacher/questions（子功能 002 FR-001、FR-002、FR-014；contracts）。

所有端點都要求老師身分：非老師由 RoleGuard 回 403，回應不含任何題目資訊（FR-003）。
"""

from __future__ import annotations

from fastapi import APIRouter, Request

from quiz_app.api.deps import TeacherSession, get_container
from quiz_app.api.schemas import ImportQuestionsRequest, QuestionSetResponse

router = APIRouter(prefix="/api/teacher/questions", tags=["questions"])


@router.get("", response_model=QuestionSetResponse)
async def get_question_set(session: TeacherSession, request: Request) -> QuestionSetResponse:
    """目前活動的題目清單；尚未匯入或沒有活動時為 null（FR-018、FR-019；AC-018、AC-019）。"""
    question_set = get_container(request).question_import_service.get_question_set(session)
    payload = question_set.to_summary_payload() if question_set is not None else None
    return QuestionSetResponse.model_validate({"question_set": payload})


@router.post("/import", response_model=QuestionSetResponse)
async def import_questions(
    body: ImportQuestionsRequest, session: TeacherSession, request: Request
) -> QuestionSetResponse:
    """以 Google 試算表網址匯入並整份取代目前活動的題目（AC-001 ~ AC-031）。"""
    service = get_container(request).question_import_service
    question_set = await service.import_questions(session, body.sheet_url)
    return QuestionSetResponse.model_validate({"question_set": question_set.to_summary_payload()})
