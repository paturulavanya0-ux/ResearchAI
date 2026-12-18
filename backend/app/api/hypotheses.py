"""Hypotheses, experimental designs, and interactive SciPy/Statsmodels endpoints."""

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_owned_project
from app.db.database import get_db
from app.db.models import Experiment, ResearchHypothesis, ResearchProject, UploadedDataset
from app.schemas.schemas import (
    ExperimentResponse,
    HypothesisResponse,
    RunStatisticalTestRequest,
)
from app.services.data_analysis_service import load_dataframe
from app.services.stats_service import run_targeted_statistical_test

router = APIRouter(prefix="/api/projects/{project_id}", tags=["Hypotheses & Experiments"])


@router.get("/hypotheses", response_model=List[HypothesisResponse])
def get_project_hypotheses(
    project: ResearchProject = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    """Return generated scientific hypotheses for a project."""
    return (
        db.query(ResearchHypothesis)
        .filter(ResearchHypothesis.project_id == project.id)
        .order_by(ResearchHypothesis.created_at.desc())
        .all()
    )


@router.get("/experiments", response_model=List[ExperimentResponse])
def get_project_experiments(
    project: ResearchProject = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    """Return experimental designs and statistical calculation results for a project."""
    return (
        db.query(Experiment)
        .filter(Experiment.project_id == project.id)
        .order_by(Experiment.created_at.desc())
        .all()
    )


@router.post("/experiments/run-stats")
def run_custom_statistical_test(
    payload: RunStatisticalTestRequest,
    project: ResearchProject = Depends(get_owned_project),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Execute a specific SciPy/Statsmodels statistical test on an uploaded project dataset."""
    ds = (
        db.query(UploadedDataset)
        .filter(UploadedDataset.id == payload.dataset_id, UploadedDataset.project_id == project.id)
        .first()
    )
    if not ds:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found in this project.")

    try:
        df = load_dataframe(ds.file_path, ds.file_type)
        result = run_targeted_statistical_test(df, payload.test_type, payload.col_x, payload.col_y)
        return {"dataset": ds.original_filename, "result": result}
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
