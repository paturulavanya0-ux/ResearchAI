"""Dataset upload, automated EDA analysis, and sanitized export endpoints."""

import io
import os
import uuid
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_project
from app.core.config import get_settings
from app.core.rate_limit import enforce_rate_limit
from app.db.database import get_db
from app.db.models import DatasetAnalysis, ResearchProject, UploadedDataset, User
from app.schemas.schemas import DatasetAnalysisResponse, UploadedDatasetResponse
from app.services.data_analysis_service import (
    analyze_dataframe,
    extract_preview_and_schema,
    load_dataframe,
    sanitize_csv_cell_for_export,
    validate_uploaded_file,
)

router = APIRouter(prefix="/api", tags=["Datasets & Analysis"])


def _attach_latest_analysis(ds: UploadedDataset, db: Session) -> UploadedDatasetResponse:
    latest = (
        db.query(DatasetAnalysis)
        .filter(DatasetAnalysis.dataset_id == ds.id)
        .order_by(DatasetAnalysis.created_at.desc())
        .first()
    )
    resp = UploadedDatasetResponse.model_validate(ds)
    if latest:
        resp.latest_analysis = DatasetAnalysisResponse.model_validate(latest)
    return resp


@router.post("/projects/{project_id}/datasets/upload", response_model=UploadedDatasetResponse, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    request: Request,
    file: UploadFile = File(...),
    project: ResearchProject = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    """Safely upload a CSV or Excel dataset, parse it, and generate full EDA metrics."""
    enforce_rate_limit(request, bucket="dataset_upload", limit=25)
    settings = get_settings()

    orig_name = os.path.basename(file.filename or "dataset.csv")
    content = await file.read()

    try:
        file_type = validate_uploaded_file(orig_name, content, settings.max_upload_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    stored_name = f"{uuid.uuid4()}.{file_type}"
    target_path = settings.upload_path / stored_name
    target_path.write_bytes(content)

    try:
        df = load_dataframe(str(target_path), file_type)
        schema, preview = extract_preview_and_schema(df)
        analysis_dict = analyze_dataframe(df, filename=orig_name)
    except Exception as exc:
        target_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to parse dataset safely: {exc}",
        ) from exc

    dataset = UploadedDataset(
        project_id=project.id,
        original_filename=orig_name,
        stored_filename=stored_name,
        file_path=str(target_path),
        file_type=file_type,
        file_size_bytes=len(content),
        row_count=int(len(df)),
        column_count=int(len(df.columns)),
        columns_schema=schema,
        preview_rows=preview,
    )
    db.add(dataset)
    db.flush()

    analysis = DatasetAnalysis(
        dataset_id=dataset.id,
        project_id=project.id,
        summary=analysis_dict["summary"],
        column_info=analysis_dict["column_info"],
        missing_value_report=analysis_dict["missing_value_report"],
        duplicate_count=analysis_dict["duplicate_count"],
        descriptive_stats=analysis_dict["descriptive_stats"],
        correlation_matrix=analysis_dict["correlation_matrix"],
        data_quality_issues=analysis_dict["data_quality_issues"],
        chart_data=analysis_dict["chart_data"],
        observations=analysis_dict["observations"],
    )
    db.add(analysis)
    db.commit()
    db.refresh(dataset)

    return _attach_latest_analysis(dataset, db)


@router.get("/projects/{project_id}/datasets", response_model=List[UploadedDatasetResponse])
def list_project_datasets(
    project: ResearchProject = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    """List uploaded datasets and their latest statistical profiling for a project."""
    datasets = (
        db.query(UploadedDataset)
        .filter(UploadedDataset.project_id == project.id)
        .order_by(UploadedDataset.created_at.desc())
        .all()
    )
    return [_attach_latest_analysis(ds, db) for ds in datasets]


def _get_owned_dataset(dataset_id: str, current_user: User, db: Session) -> UploadedDataset:
    ds = db.query(UploadedDataset).filter(UploadedDataset.id == dataset_id).first()
    if not ds:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dataset not found.")
    proj = db.query(ResearchProject).filter(ResearchProject.id == ds.project_id).first()
    if not proj or proj.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this dataset.")
    return ds


@router.get("/datasets/{dataset_id}/analysis", response_model=DatasetAnalysisResponse)
def get_dataset_analysis(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve (or compute) exploratory analysis for a specific dataset."""
    ds = _get_owned_dataset(dataset_id, current_user, db)
    latest = (
        db.query(DatasetAnalysis)
        .filter(DatasetAnalysis.dataset_id == ds.id)
        .order_by(DatasetAnalysis.created_at.desc())
        .first()
    )
    if latest:
        return latest

    df = load_dataframe(ds.file_path, ds.file_type)
    analysis_dict = analyze_dataframe(df, filename=ds.original_filename)
    latest = DatasetAnalysis(
        dataset_id=ds.id,
        project_id=ds.project_id,
        **analysis_dict,
    )
    db.add(latest)
    db.commit()
    db.refresh(latest)
    return latest


@router.get("/datasets/{dataset_id}/export")
def export_dataset_results(
    dataset_id: str,
    format: str = "json",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download dataset analysis JSON or formula-sanitized CSV data."""
    ds = _get_owned_dataset(dataset_id, current_user, db)
    if format == "csv":
        df = load_dataframe(ds.file_path, ds.file_type)
        safe_df = df.apply(lambda col: col.map(sanitize_csv_cell_for_export))
        buf = io.StringIO()
        safe_df.to_csv(buf, index=False)
        buf.seek(0)
        safe_stem = Path(ds.original_filename).stem.replace(" ", "_")
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{safe_stem}_sanitized.csv"'},
        )

    latest = (
        db.query(DatasetAnalysis)
        .filter(DatasetAnalysis.dataset_id == ds.id)
        .order_by(DatasetAnalysis.created_at.desc())
        .first()
    )
    if not latest:
        raise HTTPException(status_code=404, detail="No analysis available.")
    payload = DatasetAnalysisResponse.model_validate(latest).model_dump(mode="json")
    return JSONResponse(
        content=payload,
        headers={"Content-Disposition": f'attachment; filename="{Path(ds.original_filename).stem}_analysis.json"'},
    )
