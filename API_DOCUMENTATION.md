# API Documentation — ResearchMate AI

Base URL (local): `http://127.0.0.1:8000`  
Interactive Swagger UI: `http://127.0.0.1:8000/docs`

All endpoints except `/api/health`, `/api/auth/register`, and `/api/auth/login` require authentication via either:
- `Authorization: Bearer <jwt_token>` header, or
- HttpOnly `rm_token` session cookie.

---

## 1. Health Check
- `GET /api/health` — Returns service status (`healthy` / `degraded`) and database connectivity (`connected` / `unavailable`).

## 2. Authentication (`/api/auth`)
- `POST /api/auth/register` — Register a researcher (`full_name`, `email`, `password`, optional `institution`). Enforces password complexity (8+ chars, uppercase, lowercase, digit).
- `POST /api/auth/login` — Authenticate and receive `access_token` + `user`.
- `POST /api/auth/logout` — Increment user `token_version` (revokes existing tokens) and clear session cookie.
- `GET /api/auth/me` — Return the authenticated user's profile.

## 3. AI Providers (`/api/providers`)
- `GET /api/providers` — List status (`groq`, `openai`, `anthropic`) with masked keys only.
- `POST /api/providers/configure` — Encrypt and store an API key server-side.
- `POST /api/providers/test` — Test live API connectivity and key validity.
- `DELETE /api/providers/{provider}` — Remove a stored user API key.

## 4. Projects & Dashboard (`/api/projects`, `/api/dashboard/stats`)
- `GET /api/dashboard/stats` — Project KPIs, recent projects, and recent agent activity.
- `GET /api/projects` — List projects owned by current user.
- `POST /api/projects` — Create a new research project (`title`, `question`, `domain`, optional `objectives`, `ai_provider`).
- `GET /api/projects/{project_id}` — Fetch project details (enforces ownership).
- `DELETE /api/projects/{project_id}` — Delete project and cascaded records.

## 5. Multi-Agent LangGraph Workflow (`/api/projects/{project_id}`)
- `POST /api/projects/{project_id}/run` — Launch all 7 agents (`?sync=true` runs synchronously; default runs in background).
- `POST /api/projects/{project_id}/retry` — Retry from the failed agent or a specified `from_agent` node.
- `GET /api/projects/{project_id}/status` — Poll live workflow status, progress %, all 7 `agents`, and delegated `tasks`.

## 6. Literature Review (`/api/literature`, `/api/projects/{project_id}/literature`)
- `POST /api/literature/search` — Search Crossref and OpenAlex live (`query`, `limit`, optional `save_to_project_id`).
- `GET /api/projects/{project_id}/literature` — List retrieved project papers with DOI, abstract, and `full_text_available` flag.

## 7. Datasets & Profiling (`/api/projects/{project_id}/datasets`, `/api/datasets`)
- `POST /api/projects/{project_id}/datasets/upload` — Multipart upload for `.csv`, `.xlsx`, `.xls` (max 15 MB); parses and saves `DatasetAnalysis`.
- `GET /api/projects/{project_id}/datasets` — List uploaded datasets and latest analysis.
- `GET /api/datasets/{dataset_id}/analysis` — Retrieve full EDA payload and Recharts chart series.
- `GET /api/datasets/{dataset_id}/export?format=json|csv` — Export analysis JSON or formula-sanitized CSV.

## 8. Hypotheses & Experiments (`/api/projects/{project_id}`)
- `GET /api/projects/{project_id}/hypotheses` — List generated hypotheses ($H_0$, $H_1$, reasoning, evidence, limitations).
- `GET /api/projects/{project_id}/experiments` — List experimental design and automated SciPy/Statsmodels findings.
- `POST /api/projects/{project_id}/experiments/run-stats` — Run a targeted statistical test (`pearson_correlation`, `spearman_correlation`, `ols_regression`, `independent_ttest`, `anova`, `chi_square`).

## 9. Critic Validation (`/api/projects/{project_id}/validation`)
- `GET /api/projects/{project_id}/validation` — List Critic & Validation Agent audit reports.
- `POST /api/projects/{project_id}/validation/rerun` — Re-run validation and report generation.

## 10. Research Reports & Exports (`/api/projects/{project_id}/report`)
- `GET /api/projects/{project_id}/report` — Retrieve the 15-section structured scientific report.
- `GET /api/projects/{project_id}/report/export/pdf` — Download formatted PDF report.
- `GET /api/projects/{project_id}/report/export/docx` — Download formatted Word (`.docx`) report.
