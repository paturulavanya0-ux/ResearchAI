"""Structured research report retrieval and PDF/DOCX export endpoints."""

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.deps import get_owned_project
from app.db.database import get_db
from app.db.models import ResearchProject, ResearchReport
from app.schemas.schemas import ResearchReportResponse
from app.services.report_service import export_report_docx, export_report_pdf

router = APIRouter(prefix="/api/projects/{project_id}", tags=["Research Reports"])


def _latest_report(project_id: str, db: Session) -> ResearchReport:
    report = (
        db.query(ResearchReport)
        .filter(ResearchReport.project_id == project_id)
        .order_by(ResearchReport.updated_at.desc())
        .first()
    )
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No research report has been generated for this project yet. Run the workflow first.",
        )
    return report


@router.get("/report", response_model=ResearchReportResponse)
def get_project_report(
    project: ResearchProject = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    """Return the latest 15-section structured scientific report for a project."""
    return _latest_report(project.id, db)


@router.get("/report/export/pdf")
def download_report_pdf(
    project: ResearchProject = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    """Export the structured scientific report as a formatted PDF file."""
    report = _latest_report(project.id, db)
    pdf_bytes = export_report_pdf(
        {
            "title": report.title,
            "sections": report.sections,
            "tables_data": report.tables_data,
            "charts_summary": report.charts_summary,
            "references": report.references,
            "validation_status": report.validation_status,
            "is_demo_mode": report.is_demo_mode,
        }
    )
    safe_name = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in Path(report.title).name)[:60]
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}_report.pdf"'},
    )


@router.get("/report/export/docx")
def download_report_docx(
    project: ResearchProject = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    """Export the structured scientific report as a Microsoft Word (.docx) file."""
    report = _latest_report(project.id, db)
    docx_bytes = export_report_docx(
        {
            "title": report.title,
            "sections": report.sections,
            "tables_data": report.tables_data,
            "charts_summary": report.charts_summary,
            "references": report.references,
            "validation_status": report.validation_status,
            "is_demo_mode": report.is_demo_mode,
        }
    )
    safe_name = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in Path(report.title).name)[:60]
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}_report.docx"'},
    )
