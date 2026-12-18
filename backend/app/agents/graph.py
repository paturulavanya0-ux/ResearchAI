"""LangGraph 7-agent coordinated scientific research workflow."""

import logging
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from langgraph.graph import END, START, StateGraph
from sqlalchemy.orm import Session

from app.agents.state import ResearchState
from app.db.database import SessionLocal
from app.db.models import (
    AgentExecution,
    DatasetAnalysis,
    Experiment,
    LiteraturePaper,
    ResearchHypothesis,
    ResearchProject,
    ResearchQuestion,
    ResearchReport,
    ResearchTask,
    UploadedDataset,
    ValidationResult,
)
from app.services.ai_provider import AIProviderError, generate_structured_output
from app.services.data_analysis_service import analyze_dataframe, load_dataframe
from app.services.literature_service import search_scientific_literature
from app.services.stats_service import run_automated_statistical_suite

logger = logging.getLogger("researchmate.agents")

AGENT_DEFINITIONS = [
    {
        "key": "research_lead",
        "name": "Research Lead Agent",
        "step_order": 1,
        "responsibility": "Decomposes the research question, defines clear objectives, and delegates tasks to the six specialist agents.",
        "progress_pct": 14,
    },
    {
        "key": "literature_review",
        "name": "Literature Review Agent",
        "step_order": 2,
        "responsibility": "Queries Crossref & OpenAlex for real peer-reviewed metadata, summarizes findings, and identifies research gaps.",
        "progress_pct": 28,
    },
    {
        "key": "data_analysis",
        "name": "Data Analysis Agent",
        "step_order": 3,
        "responsibility": "Profiles uploaded CSV/Excel datasets, checks missing values & duplicates, computes descriptive stats, and prepares visualizations.",
        "progress_pct": 42,
    },
    {
        "key": "hypothesis_generation",
        "name": "Hypothesis Generation Agent",
        "step_order": 4,
        "responsibility": "Synthesizes question, literature, and dataset insights into testable hypotheses (H0 and H1) with scientific rationale.",
        "progress_pct": 57,
    },
    {
        "key": "experiment",
        "name": "Experiment Agent",
        "step_order": 5,
        "responsibility": "Designs methodology, defines variables, and executes SciPy/Statsmodels statistical tests on uploaded datasets.",
        "progress_pct": 72,
    },
    {
        "key": "critic_validation",
        "name": "Critic & Validation Agent",
        "step_order": 6,
        "responsibility": "Audits consistency, citation provenance, statistical rigor, and biases; requests revisions when gaps are found.",
        "progress_pct": 86,
    },
    {
        "key": "report_generation",
        "name": "Report Generation Agent",
        "step_order": 7,
        "responsibility": "Compiles all verified agent findings, charts, tables, and references into a 15-section publication-ready report.",
        "progress_pct": 100,
    },
]


def ensure_agent_executions(db: Session, project_id: str) -> List[AgentExecution]:
    """Create the 7 AgentExecution rows for a project if they do not exist yet."""
    existing = (
        db.query(AgentExecution)
        .filter(AgentExecution.project_id == project_id)
        .order_by(AgentExecution.step_order)
        .all()
    )
    if len(existing) == 7:
        return existing

    db.query(AgentExecution).filter(AgentExecution.project_id == project_id).delete()
    rows: List[AgentExecution] = []
    for spec in AGENT_DEFINITIONS:
        row = AgentExecution(
            project_id=project_id,
            agent_key=spec["key"],
            agent_name=spec["name"],
            responsibility=spec["responsibility"],
            step_order=spec["step_order"],
            status="pending",
            progress=0,
        )
        db.add(row)
        rows.append(row)
    db.commit()
    return rows


def _mark_agent_start(project_id: str, agent_key: str) -> None:
    db = SessionLocal()
    try:
        proj = db.query(ResearchProject).filter(ResearchProject.id == project_id).first()
        if proj:
            proj.current_agent = agent_key
            proj.status = "running"
            proj.error_message = None
        exec_row = (
            db.query(AgentExecution)
            .filter(AgentExecution.project_id == project_id, AgentExecution.agent_key == agent_key)
            .first()
        )
        if exec_row:
            exec_row.status = "running"
            exec_row.progress = 20
            exec_row.error_message = None
            exec_row.started_at = datetime.now(timezone.utc)
        db.commit()
    finally:
        db.close()


def _mark_agent_complete(
    project_id: str,
    agent_key: str,
    summary: str,
    output_data: Dict[str, Any],
    is_demo_mode: bool,
    status_override: str = "completed",
) -> None:
    spec = next(s for s in AGENT_DEFINITIONS if s["key"] == agent_key)
    db = SessionLocal()
    try:
        exec_row = (
            db.query(AgentExecution)
            .filter(AgentExecution.project_id == project_id, AgentExecution.agent_key == agent_key)
            .first()
        )
        if exec_row:
            exec_row.status = status_override
            exec_row.progress = 100
            exec_row.output_summary = summary
            exec_row.output_data = output_data
            exec_row.is_demo_mode = is_demo_mode
            exec_row.completed_at = datetime.now(timezone.utc)

        # Update delegated task status
        task_row = (
            db.query(ResearchTask)
            .filter(ResearchTask.project_id == project_id, ResearchTask.agent_name == agent_key)
            .first()
        )
        if task_row:
            task_row.status = status_override

        proj = db.query(ResearchProject).filter(ResearchProject.id == project_id).first()
        if proj:
            proj.progress = spec["progress_pct"]
            proj.is_demo_mode = proj.is_demo_mode or is_demo_mode
        db.commit()
    finally:
        db.close()


def _mark_agent_failed(project_id: str, agent_key: str, error_msg: str) -> None:
    db = SessionLocal()
    try:
        exec_row = (
            db.query(AgentExecution)
            .filter(AgentExecution.project_id == project_id, AgentExecution.agent_key == agent_key)
            .first()
        )
        if exec_row:
            exec_row.status = "failed"
            exec_row.error_message = error_msg
            exec_row.completed_at = datetime.now(timezone.utc)

        proj = db.query(ResearchProject).filter(ResearchProject.id == project_id).first()
        if proj:
            proj.status = "failed"
            proj.current_agent = agent_key
            proj.error_message = f"{agent_key}: {error_msg}"
        db.commit()
    finally:
        db.close()


def _extract_keywords(question: str, domain: str) -> List[str]:
    stop = {
        "what", "does", "with", "from", "that", "this", "into", "between", "among",
        "effects", "effect", "impact", "study", "analysis", "research", "using", "how",
        "their", "there", "which", "where", "when", "have", "been", "being", "about",
    }
    words = re.findall(r"[a-zA-Z0-9\-]{4,}", f"{domain} {question}".lower())
    unique = []
    for w in words:
        if w not in stop and w not in unique:
            unique.append(w)
    return unique[:8] or [domain.lower()]


# =====================================================================
# AGENT 1: RESEARCH LEAD AGENT
# =====================================================================
def research_lead_node(state: ResearchState) -> Dict[str, Any]:
    if state.get("failed_agent"):
        return {}
    project_id = state["project_id"]
    _mark_agent_start(project_id, "research_lead")
    db = SessionLocal()
    try:
        question = state["question"]
        domain = state["domain"]
        objectives = state.get("objectives") or "Produce an evidence-backed scientific investigation."
        keywords = _extract_keywords(question, domain)

        def demo_lead() -> Dict[str, Any]:
            return {
                "research_objective": f"Investigate '{question}' within {domain}, combining verified academic literature with empirical dataset analysis and statistical validation.",
                "search_queries": [
                    f"{domain} {' '.join(keywords[:4])}",
                    question[:140],
                ],
                "research_plan": [
                    "1. Retrieve peer-reviewed literature from Crossref and OpenAlex and identify empirical gaps.",
                    "2. Profile any uploaded dataset for schema, completeness, distributions, and correlations.",
                    "3. Formulate falsifiable primary, null (H0), and alternative (H1) hypotheses.",
                    "4. Design a rigorous methodology and execute SciPy/Statsmodels statistical tests on available data.",
                    "5. Perform independent critic validation of citations, statistics, and claim alignment.",
                    "6. Compile a structured 15-section scientific research report.",
                ],
                "assigned_tasks": [
                    {"agent_name": "literature_review", "task_title": "Literature Discovery & Gap Synthesis", "description": f"Query Crossref and OpenAlex for peer-reviewed papers on {domain}: {' '.join(keywords[:5])}."},
                    {"agent_name": "data_analysis", "task_title": "Exploratory Dataset Profiling", "description": "Inspect uploaded CSV/Excel files for missing values, duplicates, descriptive metrics, and distributions."},
                    {"agent_name": "hypothesis_generation", "task_title": "Testable Hypothesis Formulation", "description": "Synthesize literature and dataset insights into formal H0 and H1 hypotheses."},
                    {"agent_name": "experiment", "task_title": "Experimental Design & Statistical Testing", "description": "Recommend experiment protocol and run SciPy/Statsmodels statistical tests on uploaded records."},
                    {"agent_name": "critic_validation", "task_title": "Scientific Audit & Consistency Validation", "description": "Verify citation integrity, statistical assumptions, and request revisions if unsupported claims appear."},
                    {"agent_name": "report_generation", "task_title": "15-Section Scientific Report Compilation", "description": "Assemble all verified outputs, charts, tables, and references into exportable PDF/DOCX."},
                ],
            }

        data, is_demo, prov_label = generate_structured_output(
            db=db,
            user_id=state["user_id"],
            preferred_provider=state.get("preferred_provider"),
            system_prompt=(
                "You are the Research Lead Agent coordinating 6 specialized scientific AI agents. "
                "Return JSON with keys: research_objective (string), search_queries (list of 2 concise academic search strings), "
                "research_plan (list of 6 step strings), assigned_tasks (list of 6 objects with keys agent_name, task_title, description; "
                "agent_name must be one of literature_review, data_analysis, hypothesis_generation, experiment, critic_validation, report_generation)."
            ),
            user_prompt=f"Title: {state['title']}\nDomain: {domain}\nResearch Question: {question}\nObjectives: {objectives}",
            demo_factory=demo_lead,
        )

        # Persist parsed objective & delegated tasks
        q_row = db.query(ResearchQuestion).filter(ResearchQuestion.project_id == project_id).first()
        if q_row:
            q_row.parsed_objective = data.get("research_objective", "")
            q_row.keywords = keywords

        db.query(ResearchTask).filter(ResearchTask.project_id == project_id).delete()
        tasks_data = data.get("assigned_tasks") or demo_lead()["assigned_tasks"]
        for idx, t in enumerate(tasks_data, start=1):
            db.add(
                ResearchTask(
                    project_id=project_id,
                    agent_name=t.get("agent_name", "literature_review"),
                    task_title=str(t.get("task_title", "Research Subtask"))[:250],
                    description=str(t.get("description", "")),
                    status="pending",
                    priority=idx,
                )
            )
        db.commit()

        summary = f"Defined research objective and delegated {len(tasks_data)} coordinated tasks across the specialist agents."
        _mark_agent_complete(project_id, "research_lead", summary, data, is_demo)
        return {
            "lead_output": data,
            "search_queries": data.get("search_queries") or [question[:140]],
            "is_demo_mode": bool(state.get("is_demo_mode")) or is_demo,
            "provider_label": prov_label,
        }
    except AIProviderError as exc:
        _mark_agent_failed(project_id, "research_lead", str(exc))
        return {"failed_agent": "research_lead", "error_message": str(exc)}
    except Exception as exc:
        _mark_agent_failed(project_id, "research_lead", str(exc))
        return {"failed_agent": "research_lead", "error_message": str(exc)}
    finally:
        db.close()


# =====================================================================
# AGENT 2: LITERATURE REVIEW AGENT
# =====================================================================
def literature_review_node(state: ResearchState) -> Dict[str, Any]:
    if state.get("failed_agent"):
        return {}
    project_id = state["project_id"]
    _mark_agent_start(project_id, "literature_review")
    db = SessionLocal()
    try:
        queries = state.get("search_queries") or [state["question"][:140]]
        primary_query = queries[0] if queries else state["question"][:140]
        lit_res = search_scientific_literature(primary_query, limit=8)
        papers = lit_res["papers"]
        if not papers and len(queries) > 1:
            lit_res = search_scientific_literature(queries[1], limit=8)
            papers = lit_res["papers"]

        paper_briefs = [
            {
                "title": p["title"],
                "year": p.get("publication_year"),
                "doi": p.get("doi"),
                "abstract": (p.get("abstract") or "")[:400],
            }
            for p in papers[:6]
        ]

        def demo_lit() -> Dict[str, Any]:
            if papers:
                gap_note = (
                    f"Retrieved {len(papers)} real bibliographic records from Crossref/OpenAlex. "
                    f"{lit_res['unavailable_full_text_count']} paper(s) do not provide open-access full text, "
                    "highlighting the need for direct empirical verification on domain datasets."
                )
            else:
                gap_note = (
                    "External Crossref/OpenAlex queries returned zero records or were unreachable; "
                    "no citations were fabricated. Researchers should refine keywords or retry literature retrieval."
                )
            return {
                "overall_synthesis": (
                    f"Literature review scanned Crossref and OpenAlex for '{primary_query}', retrieving {len(papers)} "
                    f"verified metadata entries ({lit_res['unavailable_full_text_count']} without open full-text PDFs)."
                ),
                "research_gaps": [
                    gap_note,
                    f"Limited multi-variable quantitative replication connecting {state['domain']} factors directly to local empirical datasets.",
                ],
                "paper_annotations": [
                    {
                        "title": p["title"],
                        "key_findings": (p.get("abstract") or "Abstract unavailable in API metadata; inspect DOI landing page.")[:280],
                        "research_gaps": "Full-text protocol and raw dataset details require verification." if not p.get("full_text_available") else "Open-access record available for full-text inspection.",
                    }
                    for p in papers
                ],
            }

        synth, is_demo, _ = generate_structured_output(
            db=db,
            user_id=state["user_id"],
            preferred_provider=state.get("preferred_provider"),
            system_prompt=(
                "You are the Literature Review Agent. Summarize ONLY the real papers provided in the prompt. "
                "NEVER invent papers, authors, or DOIs. Explicitly note when abstracts or full texts are unavailable. "
                "Return JSON with keys: overall_synthesis (string), research_gaps (list of strings), "
                "paper_annotations (list of {title, key_findings, research_gaps})."
            ),
            user_prompt=(
                f"Research Question: {state['question']}\n"
                f"Retrieved Papers (Crossref/OpenAlex): {paper_briefs}\n"
                f"Unavailable Full-Text Count: {lit_res['unavailable_full_text_count']}\n"
                f"API Errors: {lit_res['errors']}"
            ),
            demo_factory=demo_lit,
        )

        # Persist LiteraturePaper records
        db.query(LiteraturePaper).filter(LiteraturePaper.project_id == project_id).delete()
        ann_by_title = {
            (a.get("title") or "").strip().lower(): a
            for a in (synth.get("paper_annotations") or [])
            if isinstance(a, dict)
        }
        saved_papers: List[Dict[str, Any]] = []
        for p in papers:
            ann = ann_by_title.get(p["title"].strip().lower(), {})
            kf = ann.get("key_findings") or (p.get("abstract") or "Abstract unavailable in source metadata.")[:300]
            rg = ann.get("research_gaps") or (
                "Full text unavailable via open-access API; metadata/abstract only."
                if not p.get("full_text_available")
                else "Open-access full text link available."
            )
            row = LiteraturePaper(
                project_id=project_id,
                title=p["title"],
                authors=p["authors"],
                publication_year=p.get("publication_year"),
                publication_date=p.get("publication_date"),
                journal=p.get("journal"),
                doi=p.get("doi"),
                source_url=p.get("source_url"),
                source_api=p["source_api"],
                abstract=p.get("abstract"),
                key_findings=kf,
                research_gaps=rg,
                relevance_score=p.get("relevance_score"),
                relevance_explanation=p.get("relevance_explanation"),
                full_text_available=bool(p.get("full_text_available")),
                citation_count=p.get("citation_count"),
            )
            db.add(row)
            saved_papers.append({**p, "key_findings": kf, "research_gaps": rg})
        db.commit()

        summary = (
            f"Retrieved {len(saved_papers)} verified paper(s) from Crossref & OpenAlex "
            f"({lit_res['unavailable_full_text_count']} without open-access full text)."
        )
        output_payload = {
            "papers_count": len(saved_papers),
            "unavailable_full_text_count": lit_res["unavailable_full_text_count"],
            "api_errors": lit_res["errors"],
            "overall_synthesis": synth.get("overall_synthesis", ""),
            "research_gaps": synth.get("research_gaps", []),
        }
        _mark_agent_complete(project_id, "literature_review", summary, output_payload, is_demo)
        return {
            "literature_papers": saved_papers,
            "literature_summary": output_payload,
            "is_demo_mode": bool(state.get("is_demo_mode")) or is_demo,
        }
    except AIProviderError as exc:
        _mark_agent_failed(project_id, "literature_review", str(exc))
        return {"failed_agent": "literature_review", "error_message": str(exc)}
    except Exception as exc:
        _mark_agent_failed(project_id, "literature_review", str(exc))
        return {"failed_agent": "literature_review", "error_message": str(exc)}
    finally:
        db.close()


# =====================================================================
# AGENT 3: DATA ANALYSIS AGENT
# =====================================================================
def data_analysis_node(state: ResearchState) -> Dict[str, Any]:
    if state.get("failed_agent"):
        return {}
    project_id = state["project_id"]
    _mark_agent_start(project_id, "data_analysis")
    db = SessionLocal()
    try:
        dataset = (
            db.query(UploadedDataset)
            .filter(UploadedDataset.project_id == project_id)
            .order_by(UploadedDataset.created_at.desc())
            .first()
        )
        if not dataset:
            no_data_payload = {
                "dataset_present": False,
                "summary": "No CSV or Excel dataset has been uploaded to this project yet.",
                "data_quality_issues": ["No empirical dataset uploaded; statistical computations require dataset upload."],
                "observations": [
                    "Upload a CSV or Excel dataset in the Data Analysis workspace to unlock automated profiling, quality checks, and Recharts visualizations."
                ],
            }
            _mark_agent_complete(
                project_id,
                "data_analysis",
                "No dataset uploaded yet; ready to profile CSV/Excel files once attached.",
                no_data_payload,
                False,
            )
            return {
                "dataset_present": False,
                "dataset_id": None,
                "dataset_filename": None,
                "dataset_analysis": no_data_payload,
            }

        df = load_dataframe(dataset.file_path, dataset.file_type)
        analysis = analyze_dataframe(df, filename=dataset.original_filename)

        # Persist DatasetAnalysis
        db.query(DatasetAnalysis).filter(DatasetAnalysis.dataset_id == dataset.id).delete()
        db.add(
            DatasetAnalysis(
                dataset_id=dataset.id,
                project_id=project_id,
                summary=analysis["summary"],
                column_info=analysis["column_info"],
                missing_value_report=analysis["missing_value_report"],
                duplicate_count=analysis["duplicate_count"],
                descriptive_stats=analysis["descriptive_stats"],
                correlation_matrix=analysis["correlation_matrix"],
                data_quality_issues=analysis["data_quality_issues"],
                chart_data=analysis["chart_data"],
                observations=analysis["observations"],
            )
        )
        db.commit()

        _mark_agent_complete(
            project_id,
            "data_analysis",
            analysis["summary"],
            {
                "dataset_present": True,
                "filename": dataset.original_filename,
                "row_count": dataset.row_count,
                "column_count": dataset.column_count,
                "duplicate_count": analysis["duplicate_count"],
                "data_quality_issues": analysis["data_quality_issues"],
                "observations": analysis["observations"],
            },
            False,
        )
        return {
            "dataset_present": True,
            "dataset_id": dataset.id,
            "dataset_filename": dataset.original_filename,
            "dataset_analysis": analysis,
        }
    except Exception as exc:
        _mark_agent_failed(project_id, "data_analysis", str(exc))
        return {"failed_agent": "data_analysis", "error_message": str(exc)}
    finally:
        db.close()


# =====================================================================
# AGENT 4: HYPOTHESIS GENERATION AGENT
# =====================================================================
def hypothesis_generation_node(state: ResearchState) -> Dict[str, Any]:
    if state.get("failed_agent"):
        return {}
    project_id = state["project_id"]
    _mark_agent_start(project_id, "hypothesis_generation")
    db = SessionLocal()
    try:
        papers = state.get("literature_papers") or []
        analysis = state.get("dataset_analysis") or {}
        revision_feedback = state.get("revision_feedback") or ""
        numeric_vars = list((analysis.get("descriptive_stats") or {}).get("numeric", {}).keys())
        cat_vars = list((analysis.get("descriptive_stats") or {}).get("categorical", {}).keys())

        def demo_hyp() -> Dict[str, Any]:
            var_context = (
                f"observed dataset variables ({', '.join((numeric_vars + cat_vars)[:4])})"
                if numeric_vars or cat_vars
                else f"key predictors and outcomes in {state['domain']}"
            )
            evidence_items = []
            for p in papers[:3]:
                cite = f"{p['title'][:80]} ({p.get('publication_year') or 'n.d.'})"
                if p.get("doi"):
                    cite += f" [DOI: {p['doi']}]"
                evidence_items.append(cite)
            if analysis.get("observations"):
                evidence_items.extend(analysis["observations"][:2])
            if not evidence_items:
                evidence_items.append("Derived from the research question structure (no uploaded dataset or external papers available yet).")

            primary = {
                "title": "Primary Mechanistic & Empirical Hypothesis",
                "research_hypothesis": (
                    f"Variation in {var_context} exerts a statistically significant and directionally consistent effect "
                    f"relevant to: {state['question']}"
                ),
                "null_hypothesis": (
                    f"H0: There is no statistically significant association or group difference among {var_context} "
                    f"with respect to the primary outcome (effect = 0, p >= 0.05)."
                ),
                "alternative_hypothesis": (
                    f"H1: There is a statistically significant association or difference among {var_context} "
                    f"affecting the primary outcome (effect != 0, p < 0.05)."
                ),
                "scientific_reasoning": (
                    f"Combining {len(papers)} retrieved literature record(s) with exploratory dataset profiling suggests "
                    f"that structured variation in {var_context} explains measurable variance in the study outcome."
                    + (f" Revision incorporated: {revision_feedback}" if revision_feedback else "")
                ),
                "supporting_evidence": evidence_items,
                "limitations": [
                    "Observational correlations in secondary datasets do not establish causal direction without randomized or longitudinal control.",
                    "Unmeasured confounding variables and sample size constraints may attenuate statistical power.",
                ],
            }
            return {"hypotheses": [primary]}

        data, is_demo, _ = generate_structured_output(
            db=db,
            user_id=state["user_id"],
            preferred_provider=state.get("preferred_provider"),
            system_prompt=(
                "You are the Hypothesis Generation Agent. Formulate rigorous, testable scientific hypotheses. "
                "Return JSON with key 'hypotheses' as a list of 1 to 2 objects, each having keys: "
                "title, research_hypothesis, null_hypothesis, alternative_hypothesis, scientific_reasoning, "
                "supporting_evidence (list of strings), limitations (list of strings)."
            ),
            user_prompt=(
                f"Question: {state['question']}\nDomain: {state['domain']}\n"
                f"Literature Gaps: {(state.get('literature_summary') or {}).get('research_gaps', [])}\n"
                f"Dataset Summary: {analysis.get('summary', 'No dataset')}\n"
                f"Dataset Observations: {analysis.get('observations', [])}\n"
                f"Critic Revision Feedback (if any): {revision_feedback}"
            ),
            demo_factory=demo_hyp,
        )

        hyp_list = data.get("hypotheses") or demo_hyp()["hypotheses"]
        db.query(ResearchHypothesis).filter(ResearchHypothesis.project_id == project_id).delete()
        for h in hyp_list:
            db.add(
                ResearchHypothesis(
                    project_id=project_id,
                    title=str(h.get("title", "Research Hypothesis"))[:250],
                    research_hypothesis=str(h.get("research_hypothesis", "")),
                    null_hypothesis=str(h.get("null_hypothesis", "")),
                    alternative_hypothesis=str(h.get("alternative_hypothesis", "")),
                    scientific_reasoning=str(h.get("scientific_reasoning", "")),
                    supporting_evidence=list(h.get("supporting_evidence") or []),
                    limitations=list(h.get("limitations") or []),
                )
            )
        db.commit()

        summary = f"Formulated {len(hyp_list)} testable research hypothesis/hypotheses with formal H0 and H1 statements."
        _mark_agent_complete(project_id, "hypothesis_generation", summary, {"hypotheses": hyp_list}, is_demo)
        return {
            "hypotheses": hyp_list,
            "is_demo_mode": bool(state.get("is_demo_mode")) or is_demo,
        }
    except AIProviderError as exc:
        _mark_agent_failed(project_id, "hypothesis_generation", str(exc))
        return {"failed_agent": "hypothesis_generation", "error_message": str(exc)}
    except Exception as exc:
        _mark_agent_failed(project_id, "hypothesis_generation", str(exc))
        return {"failed_agent": "hypothesis_generation", "error_message": str(exc)}
    finally:
        db.close()


# =====================================================================
# AGENT 5: EXPERIMENT AGENT
# =====================================================================
def experiment_node(state: ResearchState) -> Dict[str, Any]:
    if state.get("failed_agent"):
        return {}
    project_id = state["project_id"]
    _mark_agent_start(project_id, "experiment")
    db = SessionLocal()
    try:
        dataset_id = state.get("dataset_id")
        stats_results: Dict[str, Any] = {
            "has_computable_results": False,
            "tests_executed": [],
            "normality_checks": [],
            "recommended_tests": [],
        }

        if dataset_id:
            dataset = db.query(UploadedDataset).filter(UploadedDataset.id == dataset_id).first()
            if dataset:
                df = load_dataframe(dataset.file_path, dataset.file_type)
                stats_results = run_automated_statistical_suite(df)

        executed_tests = stats_results.get("tests_executed") or []
        numeric_vars = stats_results.get("numeric_variables") or []
        cat_vars = stats_results.get("categorical_variables") or []

        def demo_exp() -> Dict[str, Any]:
            indep = numeric_vars[:-1][:3] if len(numeric_vars) >= 2 else (cat_vars[:2] or ["Primary Exposure / Predictor"])
            dep = [numeric_vars[-1]] if numeric_vars else ["Primary Outcome Variable"]
            ctrl = cat_vars[:2] if cat_vars else ["Baseline Demographics / Covariates"]
            if executed_tests:
                interp = (
                    f"Executed {len(executed_tests)} real SciPy/Statsmodels statistical test(s) on the uploaded dataset. "
                    + " ".join(t["summary"] for t in executed_tests[:3])
                    + " Note: These results represent computational analysis of uploaded observational/experimental records, not newly conducted physical lab trials."
                )
            else:
                interp = (
                    "No uploaded dataset with sufficient numeric/categorical columns was available for statistical execution. "
                    "Proposed experimental protocol is ready for execution once empirical data is uploaded."
                )
            return {
                "experimental_design": (
                    "Quasi-experimental / observational hypothesis-testing design pairing confirmatory statistical modeling "
                    "with assumption checks (Shapiro-Wilk normality, parametric & non-parametric tests)."
                ),
                "methodology": (
                    "1. Verify variable distributions and missingness.\n"
                    "2. Check normality assumptions prior to parametric tests.\n"
                    "3. Execute bivariate correlation, group comparison (Welch t-test / Mann-Whitney U / ANOVA), and OLS linear regression.\n"
                    "4. Evaluate p-values (alpha = 0.05) alongside effect sizes (r, R²) and confidence limitations."
                ),
                "independent_variables": indep,
                "dependent_variables": dep,
                "control_variables": ctrl,
                "recommended_statistical_tests": stats_results.get("recommended_tests")
                or [
                    {"name": "Pearson & Spearman Correlation", "rationale": "Assess linear and monotonic relationships."},
                    {"name": "OLS Regression / Welch t-test", "rationale": "Quantify effect sizes and group differences."},
                ],
                "interpretation": interp,
            }

        exp_plan, is_demo, _ = generate_structured_output(
            db=db,
            user_id=state["user_id"],
            preferred_provider=state.get("preferred_provider"),
            system_prompt=(
                "You are the Experiment Agent. Design a rigorous study methodology and interpret ONLY the real statistical results provided. "
                "NEVER claim to have physically performed wet-lab or field experiments. Clearly distinguish proposed protocols from computations run on uploaded data. "
                "Return JSON with keys: experimental_design, methodology, independent_variables (list), dependent_variables (list), "
                "control_variables (list), recommended_statistical_tests (list of {name, rationale}), interpretation."
            ),
            user_prompt=(
                f"Question: {state['question']}\nHypotheses: {state.get('hypotheses', [])}\n"
                f"Executed SciPy/Statsmodels Results: {executed_tests}\n"
                f"Normality Checks: {stats_results.get('normality_checks', [])}"
            ),
            demo_factory=demo_exp,
        )

        lab_note = (
            "Statistical computations were executed via SciPy and Statsmodels on the uploaded dataset; no physical laboratory experiments were performed."
            if executed_tests
            else "No physical laboratory experiments were performed. This module specifies the proposed experimental design awaiting empirical data upload."
        )

        db.query(Experiment).filter(Experiment.project_id == project_id).delete()
        db.add(
            Experiment(
                project_id=project_id,
                experimental_design=str(exp_plan.get("experimental_design", "")),
                methodology=str(exp_plan.get("methodology", "")),
                independent_variables=list(exp_plan.get("independent_variables") or []),
                dependent_variables=list(exp_plan.get("dependent_variables") or []),
                control_variables=list(exp_plan.get("control_variables") or []),
                recommended_statistical_tests=list(exp_plan.get("recommended_statistical_tests") or []),
                statistical_results=stats_results,
                interpretation=str(exp_plan.get("interpretation", "")),
                is_simulated_lab_note=lab_note,
            )
        )
        db.commit()

        full_output = {**exp_plan, "statistical_results": stats_results, "is_simulated_lab_note": lab_note}
        summary = (
            f"Designed experiment protocol and executed {len(executed_tests)} SciPy/Statsmodels statistical test(s) on uploaded data."
            if executed_tests
            else "Designed experimental protocol and variable framework (awaiting dataset upload for statistical execution)."
        )
        _mark_agent_complete(project_id, "experiment", summary, full_output, is_demo)
        return {
            "experiment_output": full_output,
            "is_demo_mode": bool(state.get("is_demo_mode")) or is_demo,
        }
    except AIProviderError as exc:
        _mark_agent_failed(project_id, "experiment", str(exc))
        return {"failed_agent": "experiment", "error_message": str(exc)}
    except Exception as exc:
        _mark_agent_failed(project_id, "experiment", str(exc))
        return {"failed_agent": "experiment", "error_message": str(exc)}
    finally:
        db.close()


# =====================================================================
# AGENT 6: CRITIC AND VALIDATION AGENT
# =====================================================================
def critic_validation_node(state: ResearchState) -> Dict[str, Any]:
    if state.get("failed_agent"):
        return {}
    project_id = state["project_id"]
    _mark_agent_start(project_id, "critic_validation")
    db = SessionLocal()
    try:
        papers = state.get("literature_papers") or []
        lit_summary = state.get("literature_summary") or {}
        analysis = state.get("dataset_analysis") or {}
        exp_out = state.get("experiment_output") or {}
        stats_res = exp_out.get("statistical_results") or {}
        executed_tests = stats_res.get("tests_executed") or []
        rev_count = int(state.get("revision_count") or 0)
        max_revs = int(state.get("max_revisions") or 1)

        issues: List[str] = []
        recommendations: List[str] = []

        if len(papers) == 0:
            issues.append("No external peer-reviewed papers were retrieved from Crossref/OpenAlex for citation verification.")
            recommendations.append("Broaden or refine search keywords and re-run Literature Review.")
        elif lit_summary.get("unavailable_full_text_count", 0) > 0:
            issues.append(
                f"{lit_summary['unavailable_full_text_count']} cited paper(s) lack open-access full text; conclusions rely on metadata/abstracts only."
            )
            recommendations.append("Obtain full-text PDFs manually for paywalled citations before publication.")

        if not state.get("dataset_present"):
            issues.append("No empirical dataset was uploaded; hypotheses and experimental design remain untested on data.")
            recommendations.append("Upload a CSV or Excel dataset to execute confirmatory SciPy/Statsmodels analysis.")
        else:
            quality_issues = analysis.get("data_quality_issues") or []
            if quality_issues:
                issues.extend(quality_issues[:3])
                recommendations.append("Address dataset missingness, duplicates, or outliers via sensitivity analysis.")
            if not executed_tests:
                issues.append("Uploaded dataset lacked sufficient numeric/categorical structure for automated hypothesis tests.")
            else:
                # Check normality warnings
                non_normal = [n["variable"] for n in (stats_res.get("normality_checks") or []) if not n.get("normal_at_0_05")]
                if non_normal:
                    issues.append(f"Shapiro-Wilk test indicated non-normality (p < 0.05) for: {', '.join(non_normal)}; prioritize non-parametric tests.")

        # Determine whether to trigger a real revision cycle (e.g., if hypotheses lack supporting evidence or first pass flags high-severity alignment gaps)
        hyps = state.get("hypotheses") or []
        weak_hyps = any(not h.get("null_hypothesis") or not h.get("alternative_hypothesis") for h in hyps) or len(hyps) == 0
        trigger_revision = weak_hyps and rev_count < max_revs

        if state.get("is_demo_mode"):
            issues.append("Narrative synthesis ran in Demonstration Mode without an external LLM API key.")
            recommendations.append("Configure a Groq, OpenAI, or Anthropic API key in Settings for full LLM scientific reasoning.")

        score = 0.88
        score -= min(0.25, 0.06 * len(issues))
        if not papers:
            score -= 0.15
        if not executed_tests:
            score -= 0.12
        confidence_score = round(max(0.25, min(0.95, score)), 2)

        evidence_quality = "High" if confidence_score >= 0.78 else ("Moderate" if confidence_score >= 0.55 else "Preliminary / Low")
        val_status = "revision_requested" if trigger_revision else ("flagged" if len(issues) >= 3 or not executed_tests else "approved")

        def demo_critic() -> Dict[str, Any]:
            return {
                "validation_status": val_status,
                "evidence_quality": evidence_quality,
                "confidence_score": confidence_score,
                "consistency_check": (
                    f"Verified alignment between research question '{state['question'][:90]}', "
                    f"{len(hyps)} formulated hypothesis/hypotheses, and {len(executed_tests)} statistical calculation(s)."
                ),
                "citation_check": (
                    f"Audited {len(papers)} Crossref/OpenAlex records; all DOIs/URLs originate from live API responses with zero fabricated citations."
                    if papers
                    else "Zero external citations available; literature verification incomplete."
                ),
                "statistical_check": (
                    f"Audited {len(executed_tests)} SciPy/Statsmodels output(s) and {len(stats_res.get('normality_checks') or [])} normality check(s)."
                    if executed_tests
                    else "No quantitative statistical test results present to audit."
                ),
                "identified_issues": issues or ["No major structural inconsistencies detected."],
                "recommendations": recommendations or ["Proceed to human domain-expert review before external dissemination."],
                "confidence_limitations": [
                    "Automated synthesis cannot replace peer review or physical laboratory replication.",
                    "Observational statistical significance (p < 0.05) does not prove causality.",
                ],
                "revision_requested": trigger_revision,
                "revision_instructions": "Strengthen hypothesis operationalization with explicit H0/H1 bounds." if trigger_revision else "",
            }

        critic_data, is_demo, _ = generate_structured_output(
            db=db,
            user_id=state["user_id"],
            preferred_provider=state.get("preferred_provider"),
            system_prompt=(
                "You are the Critic and Validation Agent. Critically audit all upstream outputs. Never rubber-stamp weak evidence. "
                "Return JSON with keys: validation_status ('approved'|'flagged'|'revision_requested'), evidence_quality, "
                "confidence_score (0.0-1.0), consistency_check, citation_check, statistical_check, identified_issues (list), "
                "recommendations (list), confidence_limitations (list), revision_requested (bool), revision_instructions (string)."
            ),
            user_prompt=(
                f"Question: {state['question']}\nPapers count: {len(papers)}\n"
                f"Dataset Present: {state.get('dataset_present')}\n"
                f"Data Quality Issues: {analysis.get('data_quality_issues', [])}\n"
                f"Hypotheses: {hyps}\nStats Tests: {executed_tests}\n"
                f"Automated Audit Issues: {issues}\nRevision Count: {rev_count}/{max_revs}"
            ),
            demo_factory=demo_critic,
        )

        # Prevent infinite loop if LLM requests revision past max_revisions
        req_rev = bool(critic_data.get("revision_requested")) and (rev_count < max_revs)
        final_status = "revision_requested" if req_rev else (
            critic_data.get("validation_status") if critic_data.get("validation_status") in ("approved", "flagged") else val_status
        )

        db.query(ValidationResult).filter(ValidationResult.project_id == project_id).delete()
        db.add(
            ValidationResult(
                project_id=project_id,
                validation_status=final_status,
                evidence_quality=str(critic_data.get("evidence_quality", evidence_quality)),
                confidence_score=float(critic_data.get("confidence_score", confidence_score)),
                consistency_check=str(critic_data.get("consistency_check", "")),
                citation_check=str(critic_data.get("citation_check", "")),
                statistical_check=str(critic_data.get("statistical_check", "")),
                identified_issues=list(critic_data.get("identified_issues") or issues),
                recommendations=list(critic_data.get("recommendations") or recommendations),
                confidence_limitations=list(critic_data.get("confidence_limitations") or []),
                revision_requested=req_rev,
                human_verification_required=True,
            )
        )

        proj = db.query(ResearchProject).filter(ResearchProject.id == project_id).first()
        if proj and req_rev:
            proj.revision_count = rev_count + 1
        db.commit()

        summary = (
            f"Validation status: {final_status.upper()} | Evidence quality: {critic_data.get('evidence_quality', evidence_quality)} "
            f"| Confidence: {critic_data.get('confidence_score', confidence_score)}."
        )
        _mark_agent_complete(
            project_id,
            "critic_validation",
            summary,
            critic_data,
            is_demo,
            status_override="revision_requested" if req_rev else "completed",
        )
        return {
            "validation_output": {**critic_data, "validation_status": final_status},
            "needs_revision": req_rev,
            "revision_count": rev_count + (1 if req_rev else 0),
            "revision_feedback": str(critic_data.get("revision_instructions", "")) if req_rev else "",
            "is_demo_mode": bool(state.get("is_demo_mode")) or is_demo,
        }
    except AIProviderError as exc:
        _mark_agent_failed(project_id, "critic_validation", str(exc))
        return {"failed_agent": "critic_validation", "error_message": str(exc)}
    except Exception as exc:
        _mark_agent_failed(project_id, "critic_validation", str(exc))
        return {"failed_agent": "critic_validation", "error_message": str(exc)}
    finally:
        db.close()


# =====================================================================
# AGENT 7: REPORT GENERATION AGENT
# =====================================================================
def report_generation_node(state: ResearchState) -> Dict[str, Any]:
    if state.get("failed_agent"):
        return {}
    project_id = state["project_id"]
    _mark_agent_start(project_id, "report_generation")
    db = SessionLocal()
    try:
        papers = state.get("literature_papers") or []
        lit_sum = state.get("literature_summary") or {}
        analysis = state.get("dataset_analysis") or {}
        hyps = state.get("hypotheses") or []
        exp_out = state.get("experiment_output") or {}
        val_out = state.get("validation_output") or {}
        lead_out = state.get("lead_output") or {}

        stats_res = exp_out.get("statistical_results") or {}
        executed_tests = stats_res.get("tests_executed") or []
        is_demo_any = bool(state.get("is_demo_mode"))

        # Build structured tables for report & PDF/DOCX export
        tables_data: List[Dict[str, Any]] = []
        if executed_tests:
            tables_data.append(
                {
                    "title": "Table 1: Statistical Hypothesis Test Results",
                    "headers": ["Test", "Variables", "N", "Statistic", "p-value", "Significant (p<0.05)"],
                    "rows": [
                        [
                            t.get("test_name", ""),
                            ", ".join(t.get("variables") or []),
                            t.get("n", ""),
                            f"{t.get('statistic_label', '')}={t.get('statistic', '')}",
                            t.get("p_value", ""),
                            "Yes" if t.get("significant_at_0_05") else "No",
                        ]
                        for t in executed_tests
                    ],
                }
            )
        num_stats = (analysis.get("descriptive_stats") or {}).get("numeric") or {}
        if num_stats:
            tables_data.append(
                {
                    "title": "Table 2: Descriptive Statistics Summary",
                    "headers": ["Variable", "Count", "Mean", "Median", "Std Dev", "Min", "Max"],
                    "rows": [
                        [col, s.get("count"), s.get("mean"), s.get("median"), s.get("std"), s.get("min"), s.get("max")]
                        for col, s in list(num_stats.items())[:10]
                    ],
                }
            )

        references = [
            {
                "title": p.get("title"),
                "authors": p.get("authors") or [],
                "publication_year": p.get("publication_year"),
                "doi": p.get("doi"),
                "source_url": p.get("source_url"),
                "source_api": p.get("source_api"),
                "full_text_available": p.get("full_text_available", False),
            }
            for p in papers
        ]

        def demo_report_sections() -> Dict[str, str]:
            hyp_text = "\n\n".join(
                f"**{h.get('title')}**\n- Research Hypothesis: {h.get('research_hypothesis')}\n"
                f"- Null Hypothesis (H0): {h.get('null_hypothesis')}\n"
                f"- Alternative Hypothesis (H1): {h.get('alternative_hypothesis')}\n"
                f"- Reasoning: {h.get('scientific_reasoning')}"
                for h in hyps
            ) or "No hypotheses recorded."

            lit_text = (
                f"{lit_sum.get('overall_synthesis', '')}\n\n"
                + "\n".join(
                    f"- {p.get('title')} ({p.get('publication_year') or 'n.d.'}): {p.get('key_findings') or ''}"
                    for p in papers[:6]
                )
                if papers
                else "No peer-reviewed papers were retrieved from Crossref or OpenAlex for this run."
            )

            stats_text = (
                "\n".join(f"- {t['summary']}" for t in executed_tests)
                if executed_tests
                else "No dataset statistical calculations were executed (upload a CSV/Excel dataset to generate empirical findings)."
            )

            ref_lines = "\n".join(
                f"[{i}] {', '.join(p.get('authors') or ['Unknown'])} ({p.get('publication_year') or 'n.d.'}). {p.get('title')}. "
                f"{'DOI: ' + p['doi'] if p.get('doi') else p.get('source_url') or ''}"
                for i, p in enumerate(papers, start=1)
            ) or "No verified external references available."

            return {
                "title": state["title"],
                "abstract": (
                    f"This investigation addresses '{state['question']}' in the domain of {state['domain']}. "
                    f"Using ResearchMate AI's seven-agent workflow, {len(papers)} bibliographic records were reviewed and "
                    f"{len(executed_tests)} statistical test(s) were executed. Validation status: {val_out.get('validation_status', 'flagged').upper()}."
                ),
                "introduction": (
                    f"Domain Context: {state['domain']}.\n"
                    f"Research Objective: {lead_out.get('research_objective', state.get('objectives') or state['question'])}"
                ),
                "research_problem": state["question"],
                "literature_review": lit_text,
                "research_gap": "\n".join(f"- {g}" for g in (lit_sum.get("research_gaps") or ["Further empirical replication required."])),
                "hypothesis": hyp_text,
                "methodology": f"{exp_out.get('experimental_design', '')}\n\n{exp_out.get('methodology', '')}\n\n{exp_out.get('is_simulated_lab_note', '')}",
                "data_analysis": (
                    f"{analysis.get('summary', 'No dataset uploaded.')}\n\n"
                    + "\n".join(f"- {obs}" for obs in (analysis.get("observations") or []))
                ),
                "experimental_results": f"{stats_text}\n\nInterpretation: {exp_out.get('interpretation', '')}",
                "discussion": (
                    f"Synthesizing the literature evidence ({len(papers)} sources) and empirical tests ({len(executed_tests)} executed), "
                    f"the findings provide {val_out.get('evidence_quality', 'Preliminary')} evidence toward answering the research question."
                ),
                "validation": (
                    f"Status: {val_out.get('validation_status', 'flagged').upper()} | Confidence Score: {val_out.get('confidence_score', 0.0)}\n"
                    f"Consistency: {val_out.get('consistency_check', '')}\n"
                    f"Citations: {val_out.get('citation_check', '')}\n"
                    f"Statistics: {val_out.get('statistical_check', '')}"
                ),
                "limitations": "\n".join(f"- {l}" for l in (val_out.get("confidence_limitations") or []) + (val_out.get("identified_issues") or [])),
                "conclusion": (
                    f"This structured workflow established a transparent, auditable research pipeline for '{state['title']}'. "
                    "Human expert verification is recommended prior to clinical, policy, or publication decisions."
                ),
                "references": ref_lines,
            }

        sections_data, is_demo_rep, _ = generate_structured_output(
            db=db,
            user_id=state["user_id"],
            preferred_provider=state.get("preferred_provider"),
            system_prompt=(
                "You are the Report Generation Agent. Write a formal, objective scientific report synthesizing ONLY the verified inputs provided. "
                "Return JSON with exact 15 string keys: title, abstract, introduction, research_problem, literature_review, research_gap, "
                "hypothesis, methodology, data_analysis, experimental_results, discussion, validation, limitations, conclusion, references."
            ),
            user_prompt=(
                f"Title: {state['title']}\nQuestion: {state['question']}\nDomain: {state['domain']}\n"
                f"Lead Objective: {lead_out.get('research_objective', '')}\n"
                f"Literature Synthesis: {lit_sum}\nPapers: {[{'title': p['title'], 'year': p.get('publication_year'), 'doi': p.get('doi')} for p in papers]}\n"
                f"Data Analysis Summary: {analysis.get('summary', 'No dataset')}\n"
                f"Hypotheses: {hyps}\nStats Tests: {executed_tests}\n"
                f"Experiment Interpretation: {exp_out.get('interpretation', '')}\n"
                f"Validation: {val_out}"
            ),
            demo_factory=demo_report_sections,
            max_tokens=3200,
        )

        final_demo = is_demo_any or is_demo_rep
        charts_summary = analysis.get("chart_data") or {}

        db.query(ResearchReport).filter(ResearchReport.project_id == project_id).delete()
        report_row = ResearchReport(
            project_id=project_id,
            title=str(sections_data.get("title") or state["title"])[:255],
            sections={k: str(sections_data.get(k, "")) for k in demo_report_sections().keys()},
            tables_data=tables_data,
            charts_summary=charts_summary,
            references=references,
            validation_status=str(val_out.get("validation_status", "flagged")),
            is_demo_mode=final_demo,
        )
        db.add(report_row)

        proj = db.query(ResearchProject).filter(ResearchProject.id == project_id).first()
        if proj:
            proj.status = "completed"
            proj.current_agent = "report_generation"
            proj.progress = 100
            proj.is_demo_mode = final_demo
        db.commit()

        summary = "Compiled complete 15-section scientific research report ready for PDF and DOCX export."
        _mark_agent_complete(
            project_id,
            "report_generation",
            summary,
            {"report_title": report_row.title, "sections_count": 15, "references_count": len(references)},
            is_demo_rep,
        )
        return {
            "report_output": {
                "title": report_row.title,
                "sections": report_row.sections,
                "validation_status": report_row.validation_status,
            },
            "is_demo_mode": final_demo,
        }
    except AIProviderError as exc:
        _mark_agent_failed(project_id, "report_generation", str(exc))
        return {"failed_agent": "report_generation", "error_message": str(exc)}
    except Exception as exc:
        _mark_agent_failed(project_id, "report_generation", str(exc))
        return {"failed_agent": "report_generation", "error_message": str(exc)}
    finally:
        db.close()


# =====================================================================
# LANGGRAPH GRAPH ASSEMBLY
# =====================================================================
def _route_start(state: ResearchState) -> str:
    start_node = state.get("start_node") or "research_lead"
    valid_nodes = {s["key"] for s in AGENT_DEFINITIONS}
    return start_node if start_node in valid_nodes else "research_lead"


def _route_after_critic(state: ResearchState) -> str:
    if state.get("failed_agent"):
        return END
    if state.get("needs_revision"):
        return "hypothesis_generation"
    return "report_generation"


def build_research_graph():
    """Compile the coordinated 7-agent LangGraph StateGraph."""
    builder = StateGraph(ResearchState)

    builder.add_node("research_lead", research_lead_node)
    builder.add_node("literature_review", literature_review_node)
    builder.add_node("data_analysis", data_analysis_node)
    builder.add_node("hypothesis_generation", hypothesis_generation_node)
    builder.add_node("experiment", experiment_node)
    builder.add_node("critic_validation", critic_validation_node)
    builder.add_node("report_generation", report_generation_node)

    builder.add_conditional_edges(START, _route_start)
    builder.add_edge("research_lead", "literature_review")
    builder.add_edge("literature_review", "data_analysis")
    builder.add_edge("data_analysis", "hypothesis_generation")
    builder.add_edge("hypothesis_generation", "experiment")
    builder.add_edge("experiment", "critic_validation")
    builder.add_conditional_edges(
        "critic_validation",
        _route_after_critic,
        {
            "hypothesis_generation": "hypothesis_generation",
            "report_generation": "report_generation",
            END: END,
        },
    )
    builder.add_edge("report_generation", END)

    return builder.compile()


research_workflow_graph = build_research_graph()


def _hydrate_state_from_db(
    db: Session,
    project: ResearchProject,
    from_agent: Optional[str] = None,
    preferred_provider: Optional[str] = None,
) -> ResearchState:
    """Build initial ResearchState from persisted project records (supports resume/retry)."""
    q = project.questions[0] if project.questions else None
    exec_map = {e.agent_key: e for e in project.agent_executions}

    papers = [
        {
            "title": p.title,
            "authors": p.authors,
            "publication_year": p.publication_year,
            "doi": p.doi,
            "source_url": p.source_url,
            "source_api": p.source_api,
            "abstract": p.abstract,
            "key_findings": p.key_findings,
            "research_gaps": p.research_gaps,
            "full_text_available": p.full_text_available,
        }
        for p in project.literature_papers
    ]

    latest_ds = (
        db.query(UploadedDataset)
        .filter(UploadedDataset.project_id == project.id)
        .order_by(UploadedDataset.created_at.desc())
        .first()
    )
    latest_analysis = None
    if latest_ds:
        latest_analysis = (
            db.query(DatasetAnalysis)
            .filter(DatasetAnalysis.dataset_id == latest_ds.id)
            .order_by(DatasetAnalysis.created_at.desc())
            .first()
        )

    analysis_dict = {}
    if latest_analysis:
        analysis_dict = {
            "summary": latest_analysis.summary,
            "column_info": latest_analysis.column_info,
            "missing_value_report": latest_analysis.missing_value_report,
            "duplicate_count": latest_analysis.duplicate_count,
            "descriptive_stats": latest_analysis.descriptive_stats,
            "correlation_matrix": latest_analysis.correlation_matrix,
            "data_quality_issues": latest_analysis.data_quality_issues,
            "chart_data": latest_analysis.chart_data,
            "observations": latest_analysis.observations,
        }

    hyps = [
        {
            "title": h.title,
            "research_hypothesis": h.research_hypothesis,
            "null_hypothesis": h.null_hypothesis,
            "alternative_hypothesis": h.alternative_hypothesis,
            "scientific_reasoning": h.scientific_reasoning,
            "supporting_evidence": h.supporting_evidence,
            "limitations": h.limitations,
        }
        for h in project.hypotheses
    ]

    latest_exp = project.experiments[-1] if project.experiments else None
    exp_dict = (
        {
            "experimental_design": latest_exp.experimental_design,
            "methodology": latest_exp.methodology,
            "independent_variables": latest_exp.independent_variables,
            "dependent_variables": latest_exp.dependent_variables,
            "control_variables": latest_exp.control_variables,
            "recommended_statistical_tests": latest_exp.recommended_statistical_tests,
            "statistical_results": latest_exp.statistical_results,
            "interpretation": latest_exp.interpretation,
            "is_simulated_lab_note": latest_exp.is_simulated_lab_note,
        }
        if latest_exp
        else {}
    )

    lead_exec = exec_map.get("research_lead")
    lit_exec = exec_map.get("literature_review")

    return ResearchState(
        project_id=project.id,
        user_id=project.owner_id,
        title=project.title,
        domain=project.domain,
        question=q.question_text if q else project.title,
        objectives=(q.objectives if q else "") or "",
        preferred_provider=preferred_provider or project.ai_provider,
        start_node=from_agent or "research_lead",
        is_demo_mode=False,
        revision_count=project.revision_count,
        max_revisions=1,
        revision_feedback="",
        failed_agent=None,
        error_message=None,
        lead_output=(lead_exec.output_data if lead_exec and lead_exec.output_data else {}),
        search_queries=(
            (lead_exec.output_data or {}).get("search_queries", [])
            if lead_exec and lead_exec.output_data
            else []
        ),
        literature_papers=papers,
        literature_summary=(lit_exec.output_data if lit_exec and lit_exec.output_data else {}),
        dataset_present=bool(latest_ds),
        dataset_id=latest_ds.id if latest_ds else None,
        dataset_filename=latest_ds.original_filename if latest_ds else None,
        dataset_analysis=analysis_dict,
        hypotheses=hyps,
        experiment_output=exp_dict,
        validation_output={},
        needs_revision=False,
        report_output={},
    )


def execute_project_workflow(
    project_id: str,
    from_agent: Optional[str] = None,
    preferred_provider: Optional[str] = None,
) -> ResearchState:
    """Run (or retry) the full 7-agent LangGraph research workflow for a project."""
    db = SessionLocal()
    try:
        project = db.query(ResearchProject).filter(ResearchProject.id == project_id).first()
        if not project:
            raise ValueError("Research project not found.")

        ensure_agent_executions(db, project_id)
        project.status = "running"
        project.error_message = None
        if not from_agent:
            project.progress = 0
            project.is_demo_mode = False
            for ex in project.agent_executions:
                ex.status = "pending"
                ex.progress = 0
                ex.error_message = None
        else:
            start_order = next((s["step_order"] for s in AGENT_DEFINITIONS if s["key"] == from_agent), 1)
            for ex in project.agent_executions:
                if ex.step_order >= start_order:
                    ex.status = "pending"
                    ex.progress = 0
                    ex.error_message = None

        db.commit()
        db.refresh(project)
        initial_state = _hydrate_state_from_db(db, project, from_agent, preferred_provider)
    finally:
        db.close()

    final_state = research_workflow_graph.invoke(initial_state)
    return final_state
