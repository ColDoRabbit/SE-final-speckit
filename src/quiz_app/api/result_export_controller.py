"""ResultExportController：老師寫回 Guided Notes（子功能 004）。"""

from __future__ import annotations

from fastapi import APIRouter, Request, Response

from quiz_app.api.deps import TeacherSession, get_container
from quiz_app.api.schemas import ExportSummaryResponse
from quiz_app.services.result_csv_builder import ResultCsvBuilder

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


@router.get("/api/teacher/buzz/results.csv")
async def download_results_csv(session: TeacherSession, request: Request) -> Response:
    """下載最近一場已結束搶答的結果；不讀取或寫入 Google。"""
    context = get_container(request).result_export_service.export_context(session)
    document = ResultCsvBuilder().build(context)
    return Response(
        content=document.content.encode("utf-8-sig"),
        headers={
            "Content-Type": "text/csv; charset=utf-8",
            "Content-Disposition": f'attachment; filename="{document.filename}"',
            "Cache-Control": "no-store",
        },
    )
