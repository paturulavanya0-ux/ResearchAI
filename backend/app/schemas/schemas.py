"""Pydantic v2 schemas for ResearchMate AI API."""

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field


# --- Auth ---
class UserRegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    institution: Optional[str] = Field(default=None, max_length=180)


class UserLoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)


class UserResponse(BaseModel):
    id: str
    full_name: str
    email: EmailStr
    institution: Optional[str] = None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# --- AI Providers ---
class ProviderConfigureRequest(BaseModel):
    provider: Literal["groq", "openai", "anthropic"]
    api_key: str = Field(..., min_length=6, max_length=512)
    model_name: Optional[str] = Field(default=None, max_length=120)
    is_active: bool = True


class ProviderTestRequest(BaseModel):
    provider: Literal["groq", "openai", "anthropic"]
    api_key: Optional[str] = Field(default=None, max_length=512)
    model_name: Optional[str] = Field(default=None, max_length=120)


class ProviderStatusItem(BaseModel):
    provider: str
    model_name: str
    configured: bool
    source: Literal["user", "environment", "none"]
    masked_key: str = ""
    is_active: bool = False
    last_tested_at: Optional[datetime] = None
    last_test_status: Optional[str] = None


class ProviderTestResponse(BaseModel):
    provider: str
    success: bool
    message: str
    model_used: str


# --- Research Projects ---
class ProjectCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=255)
    question: str = Field(..., min_length=10, max_length=4000)
    domain: str = Field(..., min_length=2, max_length=120)
    objectives: Optional[str] = Field(default=None, max_length=4000)
    ai_provider: Literal["groq", "openai", "anthropic"] = "groq"


class ResearchQuestionResponse(BaseModel):
    id: str
    question_text: str
    objectives: Optional[str] = None
    parsed_objective: Optional[str] = None
    keywords: Optional[List[str]] = None

    model_config = {"from_attributes": True}


class ProjectResponse(BaseModel):
    id: str
    title: str
    domain: str
    status: str
    current_agent: Optional[str] = None
    progress: int
    ai_provider: str
    is_demo_mode: bool
    revision_count: int
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    questions: List[ResearchQuestionResponse] = []

    model_config = {"from_attributes": True}


class DashboardStatsResponse(BaseModel):
    total_projects: int
    completed_projects: int
    active_workflows: int
    uploaded_datasets: int
    recent_projects: List[ProjectResponse]
    recent_activity: List[Dict[str, Any]]


# --- Workflow & Agents ---
class WorkflowRunRequest(BaseModel):
    ai_provider: Optional[Literal["groq", "openai", "anthropic"]] = None
    from_agent: Optional[str] = None


class AgentExecutionResponse(BaseModel):
    id: str
    agent_key: str
    agent_name: str
    responsibility: str
    step_order: int
    status: str
    progress: int
    output_summary: Optional[str] = None
    output_data: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    is_demo_mode: bool
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ResearchTaskResponse(BaseModel):
    id: str
    agent_name: str
    task_title: str
    description: str
    status: str
    priority: int

    model_config = {"from_attributes": True}


class WorkflowStatusResponse(BaseModel):
    project_id: str
    status: str
    current_agent: Optional[str] = None
    progress: int
    is_demo_mode: bool
    revision_count: int
    error_message: Optional[str] = None
    agents: List[AgentExecutionResponse]
    tasks: List[ResearchTaskResponse]


# --- Literature ---
class LiteratureSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=400)
    limit: int = Field(default=8, ge=1, le=20)
    save_to_project_id: Optional[str] = None


class LiteraturePaperResponse(BaseModel):
    id: str
    title: str
    authors: List[str]
    publication_year: Optional[int] = None
    publication_date: Optional[str] = None
    journal: Optional[str] = None
    doi: Optional[str] = None
    source_url: Optional[str] = None
    source_api: str
    abstract: Optional[str] = None
    key_findings: Optional[str] = None
    research_gaps: Optional[str] = None
    relevance_score: Optional[float] = None
    relevance_explanation: Optional[str] = None
    full_text_available: bool
    citation_count: Optional[int] = None

    model_config = {"from_attributes": True}


# --- Datasets & Analysis ---
class DatasetAnalysisResponse(BaseModel):
    id: str
    dataset_id: str
    summary: str
    column_info: List[Dict[str, Any]]
    missing_value_report: Dict[str, Any]
    duplicate_count: int
    descriptive_stats: Dict[str, Any]
    correlation_matrix: Dict[str, Any]
    data_quality_issues: List[str]
    chart_data: Dict[str, Any]
    observations: List[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class UploadedDatasetResponse(BaseModel):
    id: str
    project_id: str
    original_filename: str
    file_type: str
    file_size_bytes: int
    row_count: int
    column_count: int
    columns_schema: Optional[List[Dict[str, Any]]] = None
    preview_rows: Optional[List[Dict[str, Any]]] = None
    created_at: datetime
    latest_analysis: Optional[DatasetAnalysisResponse] = None

    model_config = {"from_attributes": True}


# --- Hypotheses & Experiments ---
class HypothesisResponse(BaseModel):
    id: str
    title: str
    research_hypothesis: str
    null_hypothesis: str
    alternative_hypothesis: str
    scientific_reasoning: str
    supporting_evidence: List[str]
    limitations: List[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class ExperimentResponse(BaseModel):
    id: str
    experimental_design: str
    methodology: str
    independent_variables: List[str]
    dependent_variables: List[str]
    control_variables: List[str]
    recommended_statistical_tests: List[Dict[str, Any]]
    statistical_results: Dict[str, Any]
    interpretation: str
    is_simulated_lab_note: str
    created_at: datetime

    model_config = {"from_attributes": True}


class RunStatisticalTestRequest(BaseModel):
    dataset_id: str
    test_type: Literal[
        "auto",
        "pearson_correlation",
        "spearman_correlation",
        "independent_ttest",
        "anova",
        "ols_regression",
        "chi_square",
    ] = "auto"
    col_x: Optional[str] = None
    col_y: Optional[str] = None


# --- Validation ---
class ValidationResultResponse(BaseModel):
    id: str
    validation_status: str
    evidence_quality: str
    confidence_score: float
    consistency_check: str
    citation_check: str
    statistical_check: str
    identified_issues: List[str]
    recommendations: List[str]
    confidence_limitations: List[str]
    revision_requested: bool
    human_verification_required: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Reports ---
class ResearchReportResponse(BaseModel):
    id: str
    project_id: str
    title: str
    sections: Dict[str, str]
    tables_data: List[Dict[str, Any]]
    charts_summary: Dict[str, Any]
    references: List[Dict[str, Any]]
    validation_status: str
    is_demo_mode: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
