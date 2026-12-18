# Project Architecture — ResearchMate AI

This document explains how the frontend, backend, database, and seven-agent LangGraph pipeline work together in simple terms.

---

## 1. High-Level Architecture

```text
┌──────────────────────────────┐        HTTPS / JSON        ┌──────────────────────────────┐
│     Next.js 15 Frontend      │ ─────────────────────────► │     FastAPI Backend          │
│  React + TypeScript +        │ ◄───────────────────────── │  Python 3.12 + Pydantic v2   │
│  Tailwind + React Flow +     │   JWT Auth / File Upload   │  + LangGraph Orchestrator    │
│  Recharts                    │   PDF / DOCX Downloads     └──────────────┬───────────────┘
└──────────────────────────────┘                                           │
                                           ┌───────────────────────────────┼──────────────────────────────┐
                                           ▼                               ▼                              ▼
                              ┌────────────────────────┐     ┌──────────────────────────┐    ┌────────────────────────┐
                              │  SQLite (Local Dev) /  │     │  Scientific APIs & Data  │    │   AI Providers         │
                              │  PostgreSQL (Prod)     │     │  • Crossref Works API    │    │   • Groq               │
                              │  13 Relational Tables  │     │  • OpenAlex Works API    │    │   • OpenAI             │
                              └────────────────────────┘     │  • Pandas/SciPy/Stats    │    │   • Anthropic          │
                                                             └──────────────────────────┘    └────────────────────────┘
```

---

## 2. The Seven-Agent LangGraph Workflow

Implemented in `backend/app/agents/graph.py` using a shared `ResearchState` (`backend/app/agents/state.py`):

1. **`research_lead_node`** — Parses the user's question and objectives, generates academic search queries, and creates 6 delegated `ResearchTask` database records.
2. **`literature_review_node`** — Queries Crossref and OpenAlex live, deduplicates papers by DOI/title, saves `LiteraturePaper` records, and summarizes findings and gaps while explicitly marking papers without open-access full text.
3. **`data_analysis_node`** — Loads the latest uploaded CSV/Excel file with Pandas, profiles schema, missing values, duplicates, descriptive stats, Pearson correlation matrix, and chart payloads (`DatasetAnalysis`).
4. **`hypothesis_generation_node`** — Combines research question, literature gaps, dataset observations, and any critic revision feedback to save `ResearchHypothesis` records with $H_0$ and $H_1$.
5. **`experiment_node`** — Defines independent, dependent, and control variables, proposes methodology, and runs real **SciPy** and **Statsmodels** computations (`run_automated_statistical_suite`) when data is present (`Experiment`).
6. **`critic_validation_node`** — Reviews outputs across all upstream nodes (`ValidationResult`). Uses a conditional LangGraph edge (`_route_after_critic`) to route back to `hypothesis_generation_node` if critical gaps require revision (up to `max_revisions`), or forward to report compilation.
7. **`report_generation_node`** — Compiles all findings, tables, charts summary, and verified references into a 15-section `ResearchReport` exportable via ReportLab (PDF) and python-docx (DOCX).

---

## 3. Database Schema (`backend/app/db/models.py`)

| Model | Table | Purpose |
| :--- | :--- | :--- |
| `User` | `users` | Researcher accounts, bcrypt hashes, token invalidation version |
| `ProviderConfig` | `provider_configs` | Fernet-encrypted user AI provider keys & test status |
| `ResearchProject` | `research_projects` | Project metadata, status, progress %, demo flag |
| `ResearchQuestion` | `research_questions` | Primary question, objectives, extracted keywords |
| `ResearchTask` | `research_tasks` | Tasks delegated by Research Lead Agent |
| `AgentExecution` | `agent_executions` | Per-agent status, progress, output JSON, and error details |
| `LiteraturePaper` | `literature_papers` | Verified metadata from Crossref & OpenAlex |
| `UploadedDataset` | `uploaded_datasets` | Uploaded CSV/Excel file metadata, schema, preview rows |
| `DatasetAnalysis` | `dataset_analyses` | Quality report, stats, correlations, Recharts payloads |
| `ResearchHypothesis` | `research_hypotheses` | Research hypothesis, $H_0$, $H_1$, evidence, limitations |
| `Experiment` | `experiments` | Design, variables, SciPy/Statsmodels output, interpretation |
| `ValidationResult` | `validation_results` | Critic checks, confidence score, issues, recommendations |
| `ResearchReport` | `research_reports` | 15-section report, tables, chart summaries, references |

---

## 4. Security Architecture

- **No Keys in Browser**: API keys entered in Settings are transmitted over HTTPS/API to FastAPI, encrypted with Fernet (`SECRET_KEY`-derived key), and stored only in the database. API responses only return masked previews (e.g., `gsk_...7890`).
- **Ownership Enforcement**: Every project, dataset, analysis, validation, and report endpoint verifies `project.owner_id == current_user.id` via `get_owned_project`.
- **Safe File Parsing**: Uploaded files are validated by extension, maximum byte size (15 MB), and binary magic bytes (`.xlsx` ZIP header / `.xls` OLE2 header), stored under UUID filenames, and sanitized against spreadsheet formula injection (`=`, `+`, `-`, `@`) when exported.
