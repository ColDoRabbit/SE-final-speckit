"""應用程式組裝：建立相依物件、掛載路由、靜態檔與 WebSocket（plan.md 結構）。"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from quiz_app.api import (
    activity_controller,
    auth_controller,
    buzz_controller,
    join_controller,
    question_controller,
    result_export_controller,
)
from quiz_app.api.error_handlers import register_error_handlers
from quiz_app.domain.enums import Role
from quiz_app.domain.models import Session
from quiz_app.infra.clock import Clock, SystemClock
from quiz_app.infra.settings import Settings
from quiz_app.integrations.google_sheets_gateway import GoogleSheetsGateway
from quiz_app.integrations.guided_notes_gateway import GuidedNotesGateway
from quiz_app.realtime.connection_hub import ConnectionHub
from quiz_app.realtime.events import EventType, ServerEvent
from quiz_app.realtime.gateway import RealtimeGateway
from quiz_app.realtime.message_router import MessageRouter
from quiz_app.realtime.presence_sweeper import PresenceSweeper
from quiz_app.repositories.activity_repository import ActivityRepository
from quiz_app.repositories.buzz_repository import BuzzRepository
from quiz_app.repositories.participant_registry import ParticipantRegistry
from quiz_app.repositories.question_repository import QuestionRepository
from quiz_app.repositories.session_store import SessionStore
from quiz_app.services.activity_service import ActivityService
from quiz_app.services.auth_service import AuthService
from quiz_app.services.buzz_service import BuzzService
from quiz_app.services.guided_notes_parser import GuidedNotesParser
from quiz_app.services.input_validator import InputValidator
from quiz_app.services.membership_service import MembershipService
from quiz_app.services.question_import_service import QuestionImportService
from quiz_app.services.result_export_service import ResultExportService
from quiz_app.services.role_guard import RoleGuard

STATIC_DIR = Path(__file__).resolve().parent / "static"
logger = logging.getLogger(__name__)
_PAGES = {"/": "index.html", "/teacher": "teacher.html", "/student": "student.html"}


@dataclass
class AppContainer:
    """所有記憶體狀態與服務的單一持有者（伺服器重新啟動後全部清空）。"""

    settings: Settings
    clock: Clock
    session_store: SessionStore
    activity_repository: ActivityRepository
    participant_registry: ParticipantRegistry
    input_validator: InputValidator
    role_guard: RoleGuard
    hub: ConnectionHub
    router: MessageRouter
    gateway: RealtimeGateway
    auth_service: AuthService
    activity_service: ActivityService
    membership_service: MembershipService
    sweeper: PresenceSweeper
    question_repository: QuestionRepository
    guided_notes_gateway: GuidedNotesGateway
    guided_notes_parser: GuidedNotesParser
    question_import_service: QuestionImportService
    buzz_repository: BuzzRepository  # 子功能 003：各活動的作答總覽
    buzz_service: BuzzService
    result_export_service: ResultExportService


def build_container(
    settings: Settings, clock: Clock, guided_notes_gateway: GuidedNotesGateway | None = None
) -> AppContainer:
    session_store = SessionStore(clock)
    activity_repository = ActivityRepository()
    participant_registry = ParticipantRegistry()
    input_validator = InputValidator()
    hub = ConnectionHub(participant_registry)
    router = MessageRouter(hub)
    membership_service = MembershipService(
        activity_repository, participant_registry, input_validator, hub, clock
    )
    question_repository = QuestionRepository()
    buzz_repository = BuzzRepository()
    gateway = guided_notes_gateway or _default_guided_notes_gateway(settings)
    parser = GuidedNotesParser()
    container = AppContainer(
        settings=settings,
        clock=clock,
        session_store=session_store,
        activity_repository=activity_repository,
        participant_registry=participant_registry,
        input_validator=input_validator,
        role_guard=RoleGuard(session_store),
        hub=hub,
        router=router,
        gateway=RealtimeGateway(session_store, hub, router),
        auth_service=AuthService(settings, session_store),
        activity_service=ActivityService(
            activity_repository,
            input_validator,
            hub,
            clock,
            membership_service,
            question_repository=question_repository,
            buzz_repository=buzz_repository,
        ),
        membership_service=membership_service,
        sweeper=PresenceSweeper(membership_service),
        question_repository=question_repository,
        guided_notes_gateway=gateway,
        guided_notes_parser=parser,
        question_import_service=QuestionImportService(
            activity_repository, gateway, parser, question_repository, clock
        ),
        buzz_repository=buzz_repository,
        buzz_service=BuzzService(
            membership_service, activity_repository, buzz_repository, input_validator, clock, hub
        ),
        result_export_service=ResultExportService(
            activity_repository, question_repository, buzz_repository, gateway
        ),
    )
    _register_realtime_handlers(container)
    return container


def _default_guided_notes_gateway(settings: Settings) -> GuidedNotesGateway:
    """未注入時使用 Google 實作；啟動時不解析金鑰，只檢查是否設定（002 research R-13）。"""
    key_file = settings.google_service_account_file
    if key_file is None or not key_file.is_file():
        # 不輸出路徑或檔案內容（憲章原則 II）
        logger.warning(
            "未設定 Google 服務帳戶金鑰（GOOGLE_SERVICE_ACCOUNT_FILE），匯入題目功能停用"
        )
    return GoogleSheetsGateway(settings)


def _register_realtime_handlers(container: AppContainer) -> None:
    """WebSocket 訊息處理器與連線初始快照（contracts/websocket.md）。"""

    def on_heartbeat(session: Session, message: dict[str, object]) -> None:
        if session.role is Role.STUDENT:  # 老師送的 heartbeat 忽略
            container.membership_service.heartbeat(session)

    def student_snapshot(session: Session) -> list[ServerEvent]:
        """已加入且未離開的學生：連線即視為一次連繫，並送出所屬活動的目前狀態。"""
        if session.role is not Role.STUDENT:
            return []
        participant = container.membership_service.get_participant(session)
        if participant is None or participant.left_at is not None:
            return []
        container.membership_service.heartbeat(session)
        activity = container.activity_repository.find_activity_by_id(participant.activity_id)
        if activity is None:
            return []
        return [
            ServerEvent(type=EventType.ACTIVITY_STATE_CHANGED, payload=activity.to_state_payload())
        ]

    def teacher_snapshot(session: Session) -> list[ServerEvent]:
        """老師連線時：目前活動存在就送出其狀態與組別列表（contracts/websocket.md）。"""
        if session.role is not Role.TEACHER:
            return []
        activity = container.activity_service.get_current_activity(session)
        if activity is None:
            return []
        entries = container.activity_service.get_roster(session, activity.activity_id)
        roster: dict[str, object] = {
            "activity_id": activity.activity_id,
            "groups": [entry.to_payload() for entry in entries],
        }
        return [
            ServerEvent(type=EventType.ACTIVITY_STATE_CHANGED, payload=activity.to_state_payload()),
            ServerEvent(type=EventType.ROSTER_UPDATED, payload=roster),
        ]

    container.router.register("heartbeat", on_heartbeat)
    container.gateway.add_snapshot_provider(student_snapshot)
    container.gateway.add_snapshot_provider(teacher_snapshot)
    # 子功能 003：排在 001 的 activity.state_changed 之後，學生送 buzz.progress、老師送 buzz.board
    container.gateway.add_snapshot_provider(container.buzz_service.progress_events)


@asynccontextmanager
async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
    """啟動時開始背景逾時檢查，關閉時取消（FR-012）。"""
    container: AppContainer = app.state.container
    task = asyncio.create_task(container.sweeper.run())
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


async def _page_route(file_name: str) -> FileResponse | HTMLResponse:
    path = STATIC_DIR / file_name
    if not path.is_file():
        return HTMLResponse("<p>此頁面尚未建立。</p>", status_code=404)
    return FileResponse(path, media_type="text/html; charset=utf-8")


def create_app(
    settings: Settings | None = None,
    clock: Clock | None = None,
    guided_notes_gateway: GuidedNotesGateway | None = None,
) -> FastAPI:
    """建立 FastAPI 應用程式；測試時可注入設定、假時鐘與假的 GuidedNotesGateway（002 R-14）。"""
    container = build_container(
        settings or Settings(), clock or SystemClock(), guided_notes_gateway
    )
    app = FastAPI(title="課堂搶答系統", lifespan=_lifespan)
    app.state.container = container
    register_error_handlers(app)
    app.include_router(auth_controller.router)
    app.include_router(activity_controller.router)
    app.include_router(join_controller.router)
    app.include_router(question_controller.router)
    app.include_router(buzz_controller.router)
    app.include_router(result_export_controller.router)

    for path, file_name in _PAGES.items():

        async def page(file_name: str = file_name) -> FileResponse | HTMLResponse:
            return await _page_route(file_name)

        app.add_api_route(path, page, methods=["GET"], include_in_schema=False, response_model=None)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.middleware("http")
    async def revalidate_frontend(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """前端檔案每次都先向伺服器確認版本（沒變時回 304），避免更新後沿用舊版 JS（002 R-21）。"""
        response = await call_next(request)
        path = request.url.path
        if path.startswith("/static/") or path in _PAGES:
            response.headers["Cache-Control"] = "no-cache"
        return response

    app.add_api_websocket_route("/ws", container.gateway.handle)
    return app
