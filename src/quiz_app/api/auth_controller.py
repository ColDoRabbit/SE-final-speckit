"""AuthController — /api/sessions（FR-001、FR-002；contracts/http-api.md）。"""

from __future__ import annotations

from fastapi import APIRouter, Request

from quiz_app.api.deps import get_container
from quiz_app.api.schemas import SessionResponse, TeacherLoginRequest

router = APIRouter(prefix="/api/sessions", tags=["sessions"])


@router.post("/teacher", status_code=201, response_model=SessionResponse)
def enter_as_teacher(body: TeacherLoginRequest, request: Request) -> SessionResponse:
    """以老師通行碼進入；成功回傳本分頁的 token。"""
    session = get_container(request).auth_service.enter_as_teacher(body.passcode)
    return SessionResponse(token=session.token, role=session.role)
