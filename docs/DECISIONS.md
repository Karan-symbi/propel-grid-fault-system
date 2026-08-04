# Architectural Decisions Record (ADR)

## DECISION-001: Preserve Existing Backend API & Business Logic

- **Context**: The challenge request explicitly instructs that backend business logic, algorithms, schemas, models, and response formats be treated as production code.
- **Decision**: All existing backend services (`LocalizationService`, `NetworkService`, `SimulatorService`, `TelemetryService`, `TicketService`, `TopologyInferenceService`) were preserved intact.
- **Additions Made**:
  1. Added FastAPI `CORSMiddleware` to allow browser access from the React frontend.
  2. Added a startup hook (`seed_if_empty`) in `main.py` so database tables and synthetic network data are generated automatically on first launch without manual intervention.
  3. Created an additive `GET /stats` endpoint to supply aggregate dashboard metrics efficiently in a single request.

---

## DECISION-002: React 19 + Vite + Tailwind CSS v4 for Frontend

- **Context**: Needed a fast, modern, responsive operator dashboard with zero bloat.
- **Decision**: Built the frontend using React 19, Vite, TypeScript, and Tailwind CSS v4.
- **Rationale**:
  - Vite provides fast build times and HMR.
  - Tailwind CSS v4 delivers clean dark mode styling using CSS theme tokens.
  - TanStack Query v5 manages state, caching, and automatic refetching after simulations.

---

## DECISION-003: React Leaflet for Geographical Grid Visualization

- **Context**: The Network page requires visual representation of poles and electrical connections using their real latitude and longitude coordinates.
- **Decision**: Integrated `react-leaflet` with CartoDB Dark basemap tiles.
- **Rationale**:
  - React Leaflet renders map layers directly inside React components.
  - Automatically calculates bounding boxes (`fitBounds`) to zoom to selected transformer poles.
  - `CircleMarker` renders vector poles color-coded by energization state (green = energized, red = de-energized).
  - `Polyline` renders connections styled by topology source (solid blue = recorded, dashed amber = inferred).

---

## DECISION-004: Multi-Stage Docker Build with Nginx SPA Proxy

- **Context**: System must start completely via a single command (`docker compose up`).
- **Decision**:
  - Backend runs via Uvicorn on Python 3.12 slim.
  - Frontend is compiled into static assets via Node 20 and served by Nginx Alpine.
  - Nginx handles SPA fallback routing (`/index.html`) and proxies `/api/*` requests to the backend container.
  - PostgreSQL container includes healthchecks (`pg_isready`) to ensure database readiness before backend startup.

---

## DECISION-005: In-Memory SQLite Pytest Suite for Localization

- **Context**: Need localized tests focusing on algorithm correctness without external infrastructure dependencies.
- **Decision**: Configured pytest suite with SQLite in-memory fixtures (`conftest.py`) that seed a test topology and verify:
  - Span fault localization
  - Device failure detection
  - Multi-transformer fault handling
  - Scheduled outage ticket suppression
  - Power restoration verification

---

## DECISION-006: Clean Operator UI for Pending Simulator Features

- **Context**: The `Simulator.tsx` page previously showed raw API paths (e.g., `POST /simulate/dt-fault`) and JSON request schemas for features that are not yet implemented in the backend (DT Fault, Feeder Fault, Storm Mode, Scheduled Outage creation).
- **Decision**: Removed all raw API endpoints and JSON shapes from the UI to maintain an operator-appropriate interface. 
- **Rationale**: 
  - Raw endpoint details are developer-debug information and do not belong in the shipped console.
  - Features that are genuinely pending backend implementation are now represented cleanly with a standard disabled "Not yet available" button.
- **Pending Backend Endpoints**:
  - `POST /simulate/dt-fault` (or equivalent for Transformer Faults)
  - `POST /simulate/feeder-fault` (or equivalent for Feeder Faults)
  - `POST /simulate/storm-mode` (or equivalent for multi-fault injections)
  - `POST /scheduled-outages` (for creating scheduled outage windows)
