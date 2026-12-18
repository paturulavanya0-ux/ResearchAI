"""SQLAlchemy ORM models for ResearchMate AI."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_uuid() -> str:
    return str(uuid.uuid4())


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    institution: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    token_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    projects: Mapped[List["ResearchProject"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )
    provider_configs: Mapped[List["ProviderConfig"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class ProviderConfig(Base, TimestampMixin):
    """Encrypted server-side AI provider configuration per user."""

    __tablename__ = "provider_configs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False)  # groq | openai | anthropic
    model_name: Mapped[str] = mapped_column(String(120), nullable=False)
    encrypted_api_key: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_tested_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_test_status: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    user: Mapped["User"] = relationship(back_populates="provider_configs")


class ResearchProject(Base, TimestampMixin):
    __tablename__ = "research_projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    owner_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    domain: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="draft", nullable=False
    )  # draft | running | completed | failed | needs_revision
    current_agent: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ai_provider: Mapped[str] = mapped_column(String(32), default="groq", nullable=False)
    is_demo_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    revision_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    owner: Mapped["User"] = relationship(back_populates="projects")
    questions: Mapped[List["ResearchQuestion"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    tasks: Mapped[List["ResearchTask"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    agent_executions: Mapped[List["AgentExecution"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    literature_papers: Mapped[List["LiteraturePaper"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    datasets: Mapped[List["UploadedDataset"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    hypotheses: Mapped[List["ResearchHypothesis"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    experiments: Mapped[List["Experiment"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    validation_results: Mapped[List["ValidationResult"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )
    reports: Mapped[List["ResearchReport"]] = relationship(
        back_populates="project", cascade="all, delete-orphan"
    )


class ResearchQuestion(Base, TimestampMixin):
    __tablename__ = "research_questions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    objectives: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    parsed_objective: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    keywords: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    project: Mapped["ResearchProject"] = relationship(back_populates="questions")


class ResearchTask(Base, TimestampMixin):
    __tablename__ = "research_tasks"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agent_name: Mapped[str] = mapped_column(String(64), nullable=False)
    task_title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    project: Mapped["ResearchProject"] = relationship(back_populates="tasks")


class AgentExecution(Base, TimestampMixin):
    __tablename__ = "agent_executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agent_key: Mapped[str] = mapped_column(String(64), nullable=False)
    agent_name: Mapped[str] = mapped_column(String(100), nullable=False)
    responsibility: Mapped[str] = mapped_column(Text, nullable=False)
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False
    )  # pending | running | completed | failed | revision_requested
    progress: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    output_data: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_demo_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    project: Mapped["ResearchProject"] = relationship(back_populates="agent_executions")


class LiteraturePaper(Base, TimestampMixin):
    __tablename__ = "literature_papers"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(Text, nullable=False)
    authors: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    publication_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    publication_date: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    journal: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    doi: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_api: Mapped[str] = mapped_column(String(32), nullable=False)  # crossref | openalex
    abstract: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    key_findings: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    research_gaps: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    relevance_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    relevance_explanation: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    full_text_available: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    citation_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    project: Mapped["ResearchProject"] = relationship(back_populates="literature_papers")


class UploadedDataset(Base, TimestampMixin):
    __tablename__ = "uploaded_datasets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(Text, nullable=False)
    file_type: Mapped[str] = mapped_column(String(16), nullable=False)  # csv | xlsx | xls
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    row_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    column_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    columns_schema: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    preview_rows: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)

    project: Mapped["ResearchProject"] = relationship(back_populates="datasets")
    analyses: Mapped[List["DatasetAnalysis"]] = relationship(
        back_populates="dataset", cascade="all, delete-orphan"
    )


class DatasetAnalysis(Base, TimestampMixin):
    __tablename__ = "dataset_analyses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    dataset_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("uploaded_datasets.id", ondelete="CASCADE"), nullable=False, index=True
    )
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    column_info: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    missing_value_report: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    duplicate_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    descriptive_stats: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    correlation_matrix: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    data_quality_issues: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    chart_data: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    observations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    dataset: Mapped["UploadedDataset"] = relationship(back_populates="analyses")


class ResearchHypothesis(Base, TimestampMixin):
    __tablename__ = "research_hypotheses"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    research_hypothesis: Mapped[str] = mapped_column(Text, nullable=False)
    null_hypothesis: Mapped[str] = mapped_column(Text, nullable=False)
    alternative_hypothesis: Mapped[str] = mapped_column(Text, nullable=False)
    scientific_reasoning: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_evidence: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    limitations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)

    project: Mapped["ResearchProject"] = relationship(back_populates="hypotheses")


class Experiment(Base, TimestampMixin):
    __tablename__ = "experiments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    experimental_design: Mapped[str] = mapped_column(Text, nullable=False)
    methodology: Mapped[str] = mapped_column(Text, nullable=False)
    independent_variables: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    dependent_variables: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    control_variables: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    recommended_statistical_tests: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    statistical_results: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    interpretation: Mapped[str] = mapped_column(Text, nullable=False)
    is_simulated_lab_note: Mapped[str] = mapped_column(
        Text,
        default="Statistical computations were executed on uploaded dataset records; no physical laboratory experiments were performed.",
        nullable=False,
    )

    project: Mapped["ResearchProject"] = relationship(back_populates="experiments")


class ValidationResult(Base, TimestampMixin):
    __tablename__ = "validation_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    validation_status: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # approved | revision_requested | flagged
    evidence_quality: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    consistency_check: Mapped[str] = mapped_column(Text, nullable=False)
    citation_check: Mapped[str] = mapped_column(Text, nullable=False)
    statistical_check: Mapped[str] = mapped_column(Text, nullable=False)
    identified_issues: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    recommendations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    confidence_limitations: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    revision_requested: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    human_verification_required: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    project: Mapped["ResearchProject"] = relationship(back_populates="validation_results")


class ResearchReport(Base, TimestampMixin):
    __tablename__ = "research_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    project_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    sections: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    tables_data: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    charts_summary: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    references: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    validation_status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    is_demo_mode: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    project: Mapped["ResearchProject"] = relationship(back_populates="reports")
