"""Literature search (Crossref & OpenAlex) and project bibliography endpoints."""

from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_project
from app.core.rate_limit import enforce_rate_limit
from app.db.database import get_db
from app.db.models import LiteraturePaper, ResearchProject, User
from app.schemas.schemas import LiteraturePaperResponse, LiteratureSearchRequest
from app.services.literature_service import search_scientific_literature

router = APIRouter(prefix="/api", tags=["Literature Review"])


@router.get("/projects/{project_id}/literature", response_model=List[LiteraturePaperResponse])
def get_project_literature(
    project: ResearchProject = Depends(get_owned_project),
    db: Session = Depends(get_db),
):
    """Return all retrieved literature papers associated with a research project."""
    return (
        db.query(LiteraturePaper)
        .filter(LiteraturePaper.project_id == project.id)
        .order_by(LiteraturePaper.relevance_score.desc())
        .all()
    )


@router.post("/literature/search")
def search_literature(
    payload: LiteratureSearchRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    """Query Crossref and OpenAlex live and optionally save results into a project."""
    enforce_rate_limit(request, bucket="lit_search", limit=30)
    res = search_scientific_literature(payload.query.strip(), limit=payload.limit)

    if payload.save_to_project_id:
        project = db.query(ResearchProject).filter(ResearchProject.id == payload.save_to_project_id).first()
        if not project:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
        if project.owner_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this project.")

        existing_dois = {
            (p.doi or "").lower()
            for p in db.query(LiteraturePaper).filter(LiteraturePaper.project_id == project.id).all()
            if p.doi
        }
        existing_titles = {
            p.title.strip().lower()
            for p in db.query(LiteraturePaper).filter(LiteraturePaper.project_id == project.id).all()
        }

        for p in res["papers"]:
            doi_l = (p.get("doi") or "").lower()
            title_l = p["title"].strip().lower()
            if (doi_l and doi_l in existing_dois) or (title_l in existing_titles):
                continue
            db.add(
                LiteraturePaper(
                    project_id=project.id,
                    title=p["title"],
                    authors=p["authors"],
                    publication_year=p.get("publication_year"),
                    publication_date=p.get("publication_date"),
                    journal=p.get("journal"),
                    doi=p.get("doi"),
                    source_url=p.get("source_url"),
                    source_api=p["source_api"],
                    abstract=p.get("abstract"),
                    key_findings=(p.get("abstract") or "Abstract unavailable in API metadata.")[:300],
                    research_gaps=(
                        "Full text unavailable via open-access API; metadata/abstract only."
                        if not p.get("full_text_available")
                        else "Open-access link available."
                    ),
                    relevance_score=p.get("relevance_score"),
                    relevance_explanation=p.get("relevance_explanation"),
                    full_text_available=bool(p.get("full_text_available")),
                    citation_count=p.get("citation_count"),
                )
            )
        db.commit()

    return res
