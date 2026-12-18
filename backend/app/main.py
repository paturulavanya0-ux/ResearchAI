"""ResearchMate AI FastAPI application entrypoint."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api import (
    auth,
    datasets,
    hypotheses,
    literature,
    projects,
    providers,
    reports,
    validation,
    workflow,
)
from app.core.config import get_settings
from app.db.database import SessionLocal, init_db

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("researchmate.api")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize database schema and upload storage on startup."""
    settings = get_settings()
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    init_db()
    logger.info("ResearchMate AI backend initialized (env=%s)", settings.ENVIRONMENT)
    yield


settings = get_settings()

app = FastAPI(
    title="ResearchMate AI API",
    description="Multi-Agent Scientific Research Automation Platform powered by FastAPI & LangGraph.",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again."},
    )


@app.get("/api/health", tags=["Health"])
def health_check():
    """Health check verifying API availability and database connectivity."""
    db_ok = False
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db_ok = True
        db.close()
    except Exception as exc:
        logger.error("Health check DB failure: %s", exc)
    return {
        "status": "healthy" if db_ok else "degraded",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "database": "connected" if db_ok else "unavailable",
    }


app.include_router(auth.router)
app.include_router(providers.router)
app.include_router(projects.router)
app.include_router(workflow.router)
app.include_router(literature.router)
app.include_router(datasets.router)
app.include_router(hypotheses.router)
app.include_router(validation.router)
app.include_router(reports.router)
