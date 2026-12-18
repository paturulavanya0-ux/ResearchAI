# Installation Guide (Beginner-Friendly)

Follow these simple steps to run **ResearchMate AI** on your computer.

---

## 1. Prerequisites

- **Python 3.12+** (or `uv`)
- **Node.js 20+ LTS** (includes `npm`)

Verify in PowerShell:
```powershell
node -v
python --version
```

---

## 2. Configure Environment Variables

1. Copy `.env.example` to `backend/.env` and customize at minimum `SECRET_KEY`:
   ```powershell
   Copy-Item .env.example backend\.env
   ```
2. (Optional) Add your AI provider API key (`GROQ_API_KEY`, `OPENAI_API_KEY`, or `ANTHROPIC_API_KEY`) to `backend/.env`—or configure it later directly inside the app's **AI Providers** page!
   > If you don't add an API key yet, the app still works in **Demonstration Mode** for narrative synthesis while keeping literature search and statistical calculations live.

3. Create `frontend/.env.local`:
   ```env
   NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
   ```

---

## 3. Start the Backend (FastAPI + LangGraph)

Open a PowerShell terminal in the project root:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

> If you haven't created `.venv` yet:
> ```powershell
> python -m venv .venv
> .\.venv\Scripts\Activate.ps1
> pip install -r requirements.txt
> ```

Check that the backend is healthy by opening:
`http://127.0.0.1:8000/api/health`

Interactive API docs (Swagger UI) are available at:
`http://127.0.0.1:8000/docs`

---

## 4. Start the Frontend (Next.js)

Open a **second** PowerShell terminal in the project root:

```powershell
cd frontend
npm.cmd install --legacy-peer-deps
npm.cmd run dev
```

Open your browser to:
`http://localhost:3000`

---

## 5. Run Automated Backend Tests

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
