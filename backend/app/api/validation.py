"""Critic and validation audit endpoints."""

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.agents.graph import execute_project_workflow
from app.api.deps import get_owned_project
from app.db.database import get_db
from app.db.models import ResearchProject, ValidationResult
from app.schemas.schemas import ValidationResultResponse

router = APIRouter(prefix="/api/projects/{project_id}", tags=["Validation"])


@router.get("/validation", response_model=List[ValidationResultResponse])
def get_validation_results(
    project: ResearchProject = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    """Return Critic and Validation Agent audit records for a project."""
    return (
        db.query(ValidationResult)
        .filter(ValidationResult.project_id == project.id)
        .order_by(ValidationResult.created_at.desc())
        .all()
    )


@router.post("/validation/rerun", response_model=List[ValidationResultResponse])
def rerun_validation(
    project: ResearchProject = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    """Re-run the Critic & Validation Agent and downstream Report Generation."""
    execute_project_workflow(project_id=project.id, from_agent="critic_validation")
    return (
        db.query(ValidationResult)
        .filter(ValidationResult.project_id == project.id)
        .order_by(ValidationResult.created_at.desc())
        .all()
    )
