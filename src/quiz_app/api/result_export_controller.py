"""ResultExportController：老師寫回 Guided Notes（子功能 004）。"""

from __future__ import annotations

from fastapi import APIRouter, Request

from quiz_app.api.deps import TeacherSession, get_container
from quiz_app.api.schemas import ExportSummaryResponse

router = APIRouter(tags=["result-export"])


@router.post(
    "/api/teacher/buzz/results/export",
    response_model=ExportSummaryResponse,
)
async def export_results_to_sheet(
    session: TeacherSession, request: Request
) -> ExportSummaryResponse:
    """老師把最近一場已結束搶答的成功答案寫回匯入時位置。"""
    summary = await get_container(request).result_export_service.export_to_sheet(session)
    return ExportSummaryResponse.model_validate({"summary": summary.to_payload()})
