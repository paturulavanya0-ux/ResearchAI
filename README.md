# ResearchMate AI

> **"Your Intelligent Scientific Research Assistant."**

ResearchMate AI is a full-stack scientific research automation and multi-agent collaboration platform. Seven specialized AI agents work together in a coordinated **LangGraph** workflow to help researchers move from a research question to literature discovery, dataset analysis, hypothesis formulation, statistical testing, validation, and publication-ready PDF/DOCX reports.

---

## Key Capabilities

1. **Coordinated 7-Agent LangGraph Workflow**
   - **Agent 1 — Research Lead Agent**: Breaks down your question into clear objectives and assigns tasks to the six specialist agents.
   - **Agent 2 — Literature Review Agent**: Queries the live **Crossref** and **OpenAlex** scientific APIs for real paper metadata, authors, DOIs, and abstracts (never invents citations, and clearly flags unavailable full-text documents).
   - **Agent 3 — Data Analysis Agent**: Inspects uploaded `.csv`, `.xlsx`, and `.xls` datasets for missing values, duplicate rows, descriptive statistics, correlations, data-quality issues, and interactive charts.
   - **Agent 4 — Hypothesis Generation Agent**: Synthesizes literature and dataset findings into testable research, null ($H_0$), and alternative ($H_1$) hypotheses.
   - **Agent 5 — Experiment Agent**: Designs experimental protocols, identifies variables, and executes real **SciPy** and **Statsmodels** statistical tests (t-tests, ANOVA, Pearson/Spearman correlations, Chi-square, OLS regression) on uploaded data.
   - **Agent 6 — Critic & Validation Agent**: Audits alignment, citations, statistical assumptions, and biases—and can trigger a revision loop back to Hypothesis Generation when gaps are found.
   - **Agent 7 — Report Generation Agent**: Compiles all verified outputs, tables, figures, and references into a 15-section structured scientific report exportable to **PDF** and **DOCX**.

2. **Configurable AI Providers + Transparent Demonstration Mode**
   - Supports **Groq**, **OpenAI**, and **Anthropic** with server-side encrypted API key storage and connection testing.
   - When no LLM API key is configured, ResearchMate AI runs in a clearly labelled **Demonstration Mode** for narrative synthesis while keeping Crossref/OpenAlex queries and Pandas/SciPy/Statsmodels computations live.

3. **Security & Isolation**
   - Bcrypt password hashing, password strength validation, JWT session tokens with logout invalidation, Fernet encryption for stored provider keys, per-user project ownership checks, rate limiting, and formula-injection-safe CSV/Excel handling.

---

## Project Structure

```text
THE INNOVATERS/
├── backend/
│   ├── app/
│   │   ├── agents/          # 7-agent LangGraph state & workflow graph
│   │   ├── api/             # FastAPI routers (auth, projects, workflow, datasets, etc.)
│   │   ├── core/            # Settings, security (bcrypt/JWT/Fernet), rate limiter
│   │   ├── db/              # SQLAlchemy engine & 13 relational models
│   │   ├── schemas/         # Pydantic v2 request/response models
│   │   ├── services/        # AI providers, Crossref/OpenAlex, EDA, SciPy/Statsmodels, PDF/DOCX
│   │   └── main.py          # FastAPI entrypoint & /api/health
│   ├── tests/               # Pytest automated test suite
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── app/             # Next.js App Router pages (10 core views + AI Settings)
│   │   ├── components/      # shadcn-style UI, React Flow graph, Navbar, ProjectShell
│   │   ├── context/         # AuthContext
│   │   └── lib/             # API client & TypeScript types
│   ├── Dockerfile
│   └── package.json
├── .env.example
├── docker-compose.yml
├── render.yaml
├── PROJECT_ARCHITECTURE.md
├── INSTALLATION_GUIDE.md
├── DEPLOYMENT_GUIDE.md
└── API_DOCUMENTATION.md
```

---

## Quick Start

See [INSTALLATION_GUIDE.md](./INSTALLATION_GUIDE.md) for step-by-step beginner instructions, or [DEPLOYMENT_GUIDE.md](./DEPLOYMENT_GUIDE.md) for hosting on Cloud Run / Render / Docker.
