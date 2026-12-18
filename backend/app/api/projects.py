"""Research project CRUD and dashboard statistics endpoints."""

from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.agents.graph import ensure_agent_executions
from app.api.deps import get_current_user, get_owned_project
from app.db.database import get_db
from app.db.models import (
    AgentExecution,
    ResearchProject,
    ResearchQuestion,
    UploadedDataset,
    User,
)
from app.schemas.schemas import (
    DashboardStatsResponse,
    ProjectCreateRequest,
    ProjectResponse,
)

router = APIRouter(prefix="/api", tags=["Research Projects"])


@router.get("/dashboard/stats", response_model=DashboardStatsResponse)
def get_dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return aggregated metrics and recent activity for the researcher's dashboard."""
    projects = (
        db.query(ResearchProject)
        .filter(ResearchProject.owner_id == current_user.id)
        .order_by(ResearchProject.updated_at.desc())
        .all()
    )
    project_ids = [p.id for p in projects]
    dataset_count = (
        db.query(UploadedDataset).filter(UploadedDataset.project_id.in_(project_ids)).count()
        if project_ids
        else 0
    )

    recent_activity = []
    if project_ids:
        recent_execs = (
            db.query(AgentExecution)
            .filter(AgentExecution.project_id.in_(project_ids), AgentExecution.status != "pending")
            .order_by(AgentExecution.updated_at.desc())
            .limit(8)
            .all()
        )
        proj_map = {p.id: p.title for p in projects}
        for ex in recent_execs:
            recent_activity.append(
                {
                    "id": ex.id,
                    "project_id": ex.project_id,
                    "project_title": proj_map.get(ex.project_id, "Project"),
                    "agent_name": ex.agent_name,
                    "status": ex.status,
                    "summary": ex.output_summary or ex.error_message or "Execution updated",
                    "timestamp": ex.updated_at.isoformat(),
                }
            )

    return DashboardStatsResponse(
        total_projects=len(projects),
        completed_projects=sum(1 for p in projects if p.status == "completed"),
        active_workflows=sum(1 for p in projects if p.status == "running"),
        uploaded_datasets=dataset_count,
        recent_projects=[ProjectResponse.model_validate(p) for p in projects[:6]],
        recent_activity=recent_activity,
    )


@router.get("/projects", response_model=List[ProjectResponse])
def list_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all research projects owned by the authenticated researcher."""
    return (
        db.query(ResearchProject)
        .filter(ResearchProject.owner_id == current_user.id)
        .order_by(ResearchProject.updated_at.desc())
        .all()
    )


@router.post("/projects", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Create a new scientific research project with its primary question and 7 agent slots."""
    project = ResearchProject(
        owner_id=current_user.id,
        title=payload.title.strip(),
        domain=payload.domain.strip(),
        status="draft",
        progress=0,
        ai_provider=payload.ai_provider,
    )
    db.add(project)
    db.flush()

    question = ResearchQuestion(
        project_id=project.id,
        question_text=payload.question.strip(),
        objectives=payload.objectives.strip() if payload.objectives else None,
    )
    db.add(question)
    db.commit()
    ensure_agent_executions(db, project.id)
    db.refresh(project)
    return project


@router.get("/projects/{project_id}", response_model=ProjectResponse)
def get_project(project: ResearchProject = Depends(get_owned_project)):
    """Retrieve a single research project owned by the user."""
    return project


@router.delete("/projects/{project_id}")
def delete_project(
    project: ResearchProject = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    """Delete a research project and all associated records."""
    db.delete(project)
    db.commit()
    return {"message": "Research project deleted."}
