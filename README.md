# Propel Grid Fault Localization System

- **Video Demonstration:** [Watch Video](https://drive.google.com/file/d/1qtj7ZUeWiTmH3vV0tLHV6DZ7OHnN3otj/view?usp=sharing)
- **GitHub Repository:** [Propel Grid Fault System](https://github.com/Karan-symbi/propel-grid-fault-system)
- **Live Demo:** [AWS Deployment](http://13.53.235.24:3000/)

> Real-time grid fault detection, localization, and incident management for power distribution networks.

## Overview

Propel Grid is a full-stack application that monitors a simulated power distribution network, automatically detects and localizes faults using BFS-based graph traversal, creates incident tickets, generates AI summaries, and verifies ticket resolution upon power restoration.

## Quick Start

```bash
git clone <repo-url>
cd propel-grid-fault-system
docker compose up
```

- **Frontend:** http://localhost:3000
- **Backend API:** http://localhost:8000
- **API Docs:** http://localhost:8000/docs

On first startup, the backend automatically generates a synthetic network (60 transformers, ~4,200 poles) and creates all database tables. No manual setup required.

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, FastAPI, SQLAlchemy, PostgreSQL |
| Frontend | React 19, Vite, TypeScript, Tailwind CSS v4 |
| Visualization | React Leaflet (OpenStreetMap / CartoDB Dark Tiles) |
| State Mgmt | TanStack Query v5 |
| Infrastructure | Docker Compose, Nginx |

## Architecture

```
┌─────────────────────────────────────────────────┐
│                   Frontend                       │
│   React 19 + Vite + TypeScript + Tailwind CSS   │
│   Served via Nginx (port 3000)                  │
└──────────────────┬──────────────────────────────┘
                   │ /api/* proxy
┌──────────────────▼──────────────────────────────┐
│                   Backend                        │
│   FastAPI + SQLAlchemy (port 8000)              │
│                                                  │
│   ┌────────────┐  ┌──────────────┐              │
│   │ Telemetry  │→ │ Localization │              │
│   │ Service    │  │ Service (BFS)│              │
│   └────────────┘  └──────┬───────┘              │
│                          │                       │
│   ┌──────────────┐  ┌───▼───────────┐           │
│   │ Outage Filter│  │ Ticket Service│           │
│   └──────────────┘  └──────┬────────┘           │
│                            │                     │
│   ┌────────────────────────▼─────┐              │
│   │ AI Summary Service           │              │
│   │ (deterministic fallback)     │              │
│   └──────────────────────────────┘              │
└──────────────────┬──────────────────────────────┘
                   │
┌──────────────────▼──────────────────────────────┐
│              PostgreSQL 16                       │
│   Tables: transformers, poles, connections,      │
│           telemetry, incidents                   │
└─────────────────────────────────────────────────┘
```

## Key Features

- **Synthetic Network Generation** — Realistic branching radial tree topology
- **BFS Fault Localization** — Finds LIVE→OFF boundaries in the connection graph
- **Span Fault Detection** — All downstream poles dark
- **Device Failure Detection** — Single pole dark, descendants still energized
- **Topology Inference** — Nearest-neighbor MST for transformers without recorded topology
- **Automatic Ticket Creation** — With duplicate prevention
- **Scheduled Outage Filtering** — Suppresses tickets during planned maintenance
- **AI Incident Summaries** — Deterministic fallback (LLM-ready)
- **Restore Verification** — Tickets auto-verified when power is restored
- **Interactive Simulator** — Inject faults and test the pipeline from the UI

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Health check |
| GET | `/health` | Database connectivity check |
| GET | `/stats/` | Dashboard aggregate statistics |
| GET | `/network/transformers` | List all transformers |
| GET | `/network/{transformer_id}` | Get network detail (poles + connections) |
| POST | `/network/generate` | Generate synthetic network |
| POST | `/telemetry/` | Receive telemetry event |
| GET | `/telemetry/latest` | Latest 100 telemetry records |
| GET | `/incidents/` | List all incidents |
| POST | `/simulate/span-fault` | Simulate span fault |
| POST | `/simulate/device-failure` | Simulate device failure |
| POST | `/simulate/restore` | Simulate power restoration |

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `DB_HOST` | `localhost` | PostgreSQL host |
| `DB_PORT` | `5432` | PostgreSQL port |
| `DB_NAME` | `propel_grid` | Database name |
| `DB_USER` | `postgres` | Database user |
| `DB_PASSWORD` | — | Database password |
| `VITE_API_URL` | `/api` | Frontend API base URL |

## Running Tests

```bash
cd backend
pip install pytest
python -m pytest tests/ -v
```

## Project Structure

```
propel-grid-fault-system/
├── backend/
│   ├── app/
│   │   ├── api/routes/        # REST endpoints
│   │   ├── core/              # Configuration
│   │   ├── database/          # SQLAlchemy setup
│   │   ├── models/            # ORM models
│   │   ├── repository/        # Data access layer
│   │   ├── schemas/           # Pydantic request/response
│   │   ├── services/          # Business logic
│   │   └── utils/             # Helpers
│   ├── tests/                 # Localization tests
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/               # Typed API clients
│   │   ├── components/        # Reusable UI
│   │   └── pages/             # Route pages
│   ├── Dockerfile
│   └── nginx.conf
├── docs/                      # Additional assets (if any)
├── ARCHITECTURE.md            # Detailed system architecture
├── DECISIONS.md               # Design decisions and rationale
├── DEPLOYMENT.md              # Deployment guide
├── AI-WORKFLOW.md             # AI usage documentation
├── docker-compose.yml
└── README.md
```

## Configuration

Copy `.env.example` to `.env` and set your values.

| Variable | Required | Description |
|---|---|---|
| `DB_HOST` | Yes | PostgreSQL host |
| `DB_PORT` | Yes | PostgreSQL port (default: 5432) |
| `DB_NAME` | Yes | Database name |
| `DB_USER` | Yes | Database user |
| `DB_PASSWORD` | Yes | Database password |
| `GEMINI_API_KEY` | **No** | Google Gemini API key for AI incident reports. Without this the system uses a deterministic template summary — no functionality is lost. Get a free key at [aistudio.google.com](https://aistudio.google.com/app/apikey). |

> **AI Summaries are optional.** When `GEMINI_API_KEY` is set, each new incident gets a structured AI-generated report (Executive Summary, Probable Root Cause, Customer Impact, Recommended Action, Priority). When it is absent or Gemini is unreachable, incidents are created normally with a deterministic fallback summary. Fault localization is never affected — see [AI-WORKFLOW.md](AI-WORKFLOW.md).

## Documentation

- [ARCHITECTURE.md](ARCHITECTURE.md) — Detailed system architecture
- [DECISIONS.md](DECISIONS.md) — Design decisions and rationale
- [DEPLOYMENT.md](DEPLOYMENT.md) — Deployment guide
- [AI-WORKFLOW.md](AI-WORKFLOW.md) — AI usage documentation

## License

This project was built for the Propel Grid Challenge.
