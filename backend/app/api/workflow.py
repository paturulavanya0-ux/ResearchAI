"""Multi-agent LangGraph workflow execution, status, and retry endpoints."""

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request
from sqlalchemy.orm import Session

from app.agents.graph import ensure_agent_executions, execute_project_workflow
from app.api.deps import get_owned_project
from app.core.rate_limit import enforce_rate_limit
from app.db.database import get_db
from app.db.models import AgentExecution, ResearchProject, ResearchTask
from app.schemas.schemas import (
    AgentExecutionResponse,
    ResearchTaskResponse,
    WorkflowRunRequest,
    WorkflowStatusResponse,
)

router = APIRouter(prefix="/api/projects/{project_id}", tags=["Multi-Agent Workflow"])


@router.post("/run", response_model=WorkflowStatusResponse)
def start_workflow(
    request: Request,
    background_tasks: BackgroundTasks,
    payload: WorkflowRunRequest = WorkflowRunRequest(),
    sync: bool = Query(default=False),
    project: ResearchProject = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    """Trigger the 7-agent LangGraph research workflow (async background or synchronous)."""
    enforce_rate_limit(request, bucket="workflow_run", limit=20)
    ensure_agent_executions(db, project.id)

    if payload.ai_provider:
        project.ai_provider = payload.ai_provider
    project.status = "running"
    project.error_message = None
    db.commit()

    if sync:
        execute_project_workflow(
            project_id=project.id,
            from_agent=payload.from_agent,
            preferred_provider=payload.ai_provider or project.ai_provider,
        )
    else:
        background_tasks.add_task(
            execute_project_workflow,
            project.id,
            payload.from_agent,
            payload.ai_provider or project.ai_provider,
        )

    return get_workflow_status(project=project, db=db)


@router.post("/retry", response_model=WorkflowStatusResponse)
def retry_workflow(
    request: Request,
    background_tasks: BackgroundTasks,
    payload: WorkflowRunRequest = WorkflowRunRequest(),
    sync: bool = Query(default=False),
    project: ResearchProject = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    """Retry a failed or incomplete workflow starting from the failed agent (or specified node)."""
    enforce_rate_limit(request, bucket="workflow_retry", limit=20)
    failed_exec = (
        db.query(AgentExecution)
        .filter(AgentExecution.project_id == project.id, AgentExecution.status == "failed")
        .order_by(AgentExecution.step_order)
        .first()
    )
    from_agent = payload.from_agent or (failed_exec.agent_key if failed_exec else "research_lead")
    project.status = "running"
    project.error_message = None
    db.commit()

    if sync:
        execute_project_workflow(
            project_id=project.id,
            from_agent=from_agent,
            preferred_provider=payload.ai_provider or project.ai_provider,
        )
    else:
        background_tasks.add_task(
            execute_project_workflow,
            project.id,
            from_agent,
            payload.ai_provider or project.ai_provider,
        )

    return get_workflow_status(project=project, db=db)


@router.get("/status", response_model=WorkflowStatusResponse)
def get_workflow_status(
    project: ResearchProject = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    """Inspect real-time status, progress, outputs, and errors for all 7 agents."""
    db.refresh(project)
    agents = ensure_agent_executions(db, project.id)
    tasks = (
        db.query(ResearchTask)
        .filter(ResearchTask.project_id == project.id)
        .order_by(ResearchTask.priority)
        .all()
    )
    return WorkflowStatusResponse(
        project_id=project.id,
        status=project.status,
        current_agent=project.current_agent,
        progress=project.progress,
        is_demo_mode=project.is_demo_mode,
        revision_count=project.revision_count,
        error_message=project.error_message,
        agents=[AgentExecutionResponse.model_validate(a) for a in agents],
        tasks=[ResearchTaskResponse.model_validate(t) for t in tasks],
    )
