# Deployment Guide — ResearchMate AI

This guide explains how to deploy **ResearchMate AI** to production using managed cloud services.

---

## Recommended Architecture

| Component | Recommended Managed Service | Why |
| :--- | :--- | :--- |
| **Database** | Managed PostgreSQL (Neon, Supabase, Cloud SQL, or Render Postgres) | Persistent relational storage across restarts |
| **Backend (FastAPI + LangGraph)** | Google Cloud Run or Render Web Service (Docker) | Scales cleanly, handles Python scientific stack (`SciPy`, `Pandas`) |
| **Frontend (Next.js 15)** | Vercel, Firebase App Hosting, or Render Web Service | Built-in HTTPS, CDN, automatic builds |

---

## Option A: One-Click Blueprint with Render (`render.yaml`)

1. Push this repository to a GitHub repository.
2. Log in to [Render](https://render.com) and click **New → Blueprint**.
3. Connect your GitHub repository containing `render.yaml`.
4. Render automatically provisions:
   - `researchmate-db` (Managed PostgreSQL)
   - `researchmate-backend` (Docker FastAPI service with `/api/health` check)
   - `researchmate-frontend` (Next.js web service)
5. In the Render dashboard for `researchmate-backend`, set your optional `GROQ_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` and update `CORS_ORIGINS` to your live frontend URL.
6. In `researchmate-frontend`, update `NEXT_PUBLIC_API_URL` to your live backend URL and redeploy.

---

## Option B: Google Cloud Run (Backend) + Firebase App Hosting / Vercel (Frontend)

### 1. Provision Managed PostgreSQL
Create a PostgreSQL database (for example on Google Cloud SQL, Neon, or Supabase) and copy its connection string in SQLAlchemy format:
```text
postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE_NAME
```

### 2. Deploy FastAPI Backend to Google Cloud Run
```bash
cd backend
gcloud run deploy researchmate-backend \
  --source . \
  --platform managed \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars "ENVIRONMENT=production,SECRET_KEY=YOUR_64_CHAR_RANDOM_SECRET,DATABASE_URL=postgresql+psycopg://...,CORS_ORIGINS=https://your-frontend-domain.com"
```
Verify the live health endpoint:
`https://YOUR_BACKEND_URL/api/health`

### 3. Deploy Next.js Frontend (Vercel or Firebase App Hosting)
- Set `NEXT_PUBLIC_API_URL` to `https://YOUR_BACKEND_URL`.
- Root directory: `frontend`
- Build command: `npm install --legacy-peer-deps && npm run build`
- Start command: `npm run start`

---

## Option C: Docker Compose (Self-Hosted / VPS)

```bash
cp .env.example .env
# Edit .env with a strong SECRET_KEY and optional AI keys
docker compose up -d --build
```
- Frontend: `http://localhost:3000`
- Backend API: `http://localhost:8000/api/health`

---

## Production Security Checklist

- [ ] Replace `SECRET_KEY` with a cryptographically random 64+ character string.
- [ ] Set `ENVIRONMENT=production` so session cookies use `Secure` flag over HTTPS.
- [ ] Set `CORS_ORIGINS` strictly to your deployed frontend domain.
- [ ] Never place API keys inside `NEXT_PUBLIC_*` environment variables.
- [ ] Use a persistent volume or cloud bucket if you need uploaded CSV/Excel files retained across ephemeral container restarts.
