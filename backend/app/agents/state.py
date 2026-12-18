"""Shared TypedDict state passed across all seven LangGraph agent nodes."""

from typing import Any, Dict, List, Optional, TypedDict


class ResearchState(TypedDict, total=False):
    project_id: str
    user_id: str
    title: str
    domain: str
    question: str
    objectives: str
    preferred_provider: str
    start_node: str

    # Shared flags & tracking
    is_demo_mode: bool
    provider_label: str
    revision_count: int
    max_revisions: int
    revision_feedback: str
    failed_agent: Optional[str]
    error_message: Optional[str]

    # Agent 1: Research Lead
    lead_output: Dict[str, Any]
    search_queries: List[str]

    # Agent 2: Literature Review
    literature_papers: List[Dict[str, Any]]
    literature_summary: Dict[str, Any]

    # Agent 3: Data Analysis
    dataset_present: bool
    dataset_id: Optional[str]
    dataset_filename: Optional[str]
    dataset_analysis: Dict[str, Any]

    # Agent 4: Hypothesis Generation
    hypotheses: List[Dict[str, Any]]

    # Agent 5: Experiment & Statistics
    experiment_output: Dict[str, Any]

    # Agent 6: Critic & Validation
    validation_output: Dict[str, Any]
    needs_revision: bool

    # Agent 7: Report Generation
    report_output: Dict[str, Any]
