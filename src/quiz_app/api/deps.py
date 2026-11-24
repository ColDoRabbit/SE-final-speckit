"""FastAPI 相依注入：解析 Bearer token 並檢查角色（FR-014、FR-019）。

身分只來自 `Authorization: Bearer <token>` 標頭，不使用 cookie（research R-01）。
相依函式只以 `Request` 取得容器，避免 FastAPI 在執行期解析 `AppContainer`
（它定義在 main.py，直接匯入會造成循環匯入）。

所有相依函式與端點都是 `async def`：FastAPI 會把同步函式丟到執行緒池執行，那會讓記憶體狀態
被多個執行緒同時修改，破壞「單一事件迴圈、同步方法天然不可分割」的前提（research R-05）。
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated

from fastapi import Depends, Header, Request

from quiz_app.domain.enums import Role
from quiz_app.domain.errors import DomainError, ErrorCode
from quiz_app.domain.models import Session

if TYPE_CHECKING:
    from quiz_app.main import AppContainer

_BEARER_PREFIX = "bearer "


def get_container(request: Request) -> AppContainer:
    """取得掛在 app.state 上的容器（一般函式，供端點內部呼叫）。"""
    container: AppContainer = request.app.state.container
    return container


async def bearer_token(authorization: Annotated[str | None, Header()] = None) -> str | None:
    """取出 Bearer token；格式不符視為沒有 token。"""
    if authorization is None or not authorization.lower().startswith(_BEARER_PREFIX):
        return None
    token = authorization[len(_BEARER_PREFIX) :].strip()
    return token or None


TokenDep = Annotated[str | None, Depends(bearer_token)]


async def current_session(request: Request, token: TokenDep) -> Session:
    """任何有效身分。"""
    return get_container(request).role_guard.require_session(token)


async def teacher_session(request: Request, token: TokenDep) -> Session:
    """只允許老師。"""
    return get_container(request).role_guard.require_teacher(token)


async def student_session(request: Request, token: TokenDep) -> Session:
    """只允許學生；老師呼叫學生功能回 FORBIDDEN。"""
    session = get_container(request).role_guard.require_session(token)
    if session.role is not Role.STUDENT:
        raise DomainError.of(ErrorCode.FORBIDDEN)
    return session


CurrentSession = Annotated[Session, Depends(current_session)]
TeacherSession = Annotated[Session, Depends(teacher_session)]
StudentSession = Annotated[Session, Depends(student_session)]
