# Deployment Guide

This guide covers running Propel Grid locally via Docker Compose and deploying to free-tier cloud platforms.

---

## Local Deployment (Docker Compose)

### Prerequisites
- Docker Engine 20.10+
- Docker Compose v2.0+

### Steps

1. **Clone the repository**:
   ```bash
   git clone <repo-url>
   cd propel-grid-fault-system
   ```

2. **Start the stack**:
   ```bash
   # Note: Create a .env file in the root directory and set GEMINI_API_KEY there if you want AI incident reports
   docker compose up --build
   ```

3. **Access services**:
   - **Frontend Dashboard**: http://localhost:3000
   - **Backend API**: http://localhost:8000
   - **Interactive API Docs (Swagger)**: http://localhost:8000/docs

> **Note**: Database tables and synthetic network data (60 transformers, ~4,200 poles) generate automatically on initial startup. If data already exists, seeding is skipped.

---

## Cloud Deployment (Free-Tier Options)

### Option 1: Render / Railway / Fly.io

#### Database (PostgreSQL)
1. Provision a free PostgreSQL instance (e.g., Supabase, Neon, Render Postgres, Railway).
2. Obtain the database connection string details: `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`.

#### Backend (FastAPI Web Service)
1. Deploy the `backend/` directory as a Docker service or Python web service.
2. Set Environment Variables:
   - `DB_HOST`: your database host
   - `DB_PORT`: `5432`
   - `DB_NAME`: `propel_grid`
   - `DB_USER`: your db user
   - `DB_PASSWORD`: your db password
   - `GEMINI_API_KEY`: *(optional)* Google Gemini API key for AI-powered incident reports. Obtain a free key at [aistudio.google.com](https://aistudio.google.com/app/apikey). **If omitted the system continues to work normally** — incidents are created with a deterministic template summary instead. No incidents are blocked or degraded.
3. Build command / Dockerfile: `backend/Dockerfile`
4. Start command: `uvicorn app.main:app --host 0.0.0.0 --port 8000`

#### Frontend (Static / SPA)
1. Deploy `frontend/` to Vercel, Netlify, or Render Static Site.
2. Set Environment Variable:
   - `VITE_API_URL`: URL of your deployed backend (e.g. `https://propel-backend.onrender.com`)
3. Build command: `npm run build`
4. Output directory: `dist`

---

## Troubleshooting

| Problem | Cause | Solution |
|---|---|---|
| Backend fails to connect to DB | Database not ready or wrong credentials | Verify `DB_HOST` in `.env` or compose file. In Docker Compose, healthchecks handle waiting for DB. |
| CORS error in browser console | Frontend origin blocked | Ensure `CORSMiddleware` in `backend/app/main.py` is active. |
| Empty Dashboard | First seed incomplete | Check backend startup logs for synthetic generation logs. |
