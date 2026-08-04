# Propel Grid System Architecture

## Overview

The Propel Grid Fault Localization System is built around a deterministic, graph-based localization engine that processes telemetry events in real time to locate electrical faults on low-voltage distribution grids.

```
                          ┌───────────────────────────┐
                          │    Browser Operator UI    │
                          │ React 19 + Vite + Tailwind│
                          └─────────────┬─────────────┘
                                        │ HTTP / JSON
                                        ▼
                          ┌───────────────────────────┐
                          │   FastAPI REST Service    │
                          └─────────────┬─────────────┘
                                        │
             ┌──────────────────────────┼──────────────────────────┐
             ▼                          ▼                          ▼
  ┌────────────────────┐     ┌────────────────────┐     ┌────────────────────┐
  │ Network Generator  │     │ Telemetry Pipeline │     │  Simulator Engine  │
  └──────────┬─────────┘     └──────────┬─────────┘     └──────────┬─────────┘
             │                          │                          │
             │                          ▼                          │
             │               ┌────────────────────┐                │
             │               │   BFS Fault Engine │                │
             │               └──────────┬─────────┘                │
             │                          │                          │
             │                          ▼                          │
             │               ┌────────────────────┐                │
             │               │ Ticket Service &   │                │
             │               │ AI Summary Engine  │                │
             │               └──────────┬─────────┘                │
             │                          │                          │
             └──────────────────────────┼──────────────────────────┘
                                        │
                                        ▼
                          ┌───────────────────────────┐
                          │   PostgreSQL Database     │
                          └───────────────────────────┘
```

---

## 1. Network Data Model & Generation

### Topology Model
- **Transformers (`transformers`)**: Represent Distribution Transformers (DTs). Identified by business ID `D-xxxx`.
- **Poles (`poles`)**: Electrical poles containing coordinates, ward/pincode, and optional telemetry device IDs (`KSPDB-xxxx`).
- **Connections (`connections`)**: Directed electrical graph representing parent-child power flow between poles (`parent_pole_id` $\rightarrow$ `child_pole_id`).

### Unknown Topology & Inference
- For transformers marked with `topology_source = UNKNOWN`, no physical parent-child connections are saved in utility databases.
- When fault localization or graph visualization is requested, `TopologyInferenceService` constructs a Minimum Spanning Tree (MST) based on Euclidean distance from the transformer location:
  1. The root pole is selected as the pole closest to the transformer.
  2. Unconnected poles are iteratively linked to their nearest connected neighbor.
  3. Distance-based confidence scores are computed ($<50\text{m} \rightarrow 0.8$, $<150\text{m} \rightarrow 0.6$, else $0.4$).

---

## 2. Localization Algorithm

Localization operates over the graph structure defined by effective connections.

```
            [Pole A (LIVE)]
                   │
                   ▼ (Connection Edge)
            [Pole B (OFF)]
                   │
         ┌─────────┴─────────┐
         ▼                   ▼
  [Pole C (OFF)]      [Pole D (OFF)]
```

### Algorithm Steps:
1. **Root Identification**: Identifies root poles (poles that never appear as a `child_pole_id` in connections).
2. **Breadth-First Search (BFS)**: Traverses the graph from root outward following electrical flow.
3. **Boundary Detection**: A fault boundary occurs at directed edge $(u, v)$ where:
   $$u.\text{is\_energized} = \text{True} \quad \land \quad v.\text{is\_energized} = \text{False}$$
4. **Fault Classification**:
   - **`SPAN_FAULT`**: If all poles in the downstream subtree of $v$ are de-energized (`OFF`).
   - **`DEVICE_FAILURE`**: If at least one pole downstream of $v$ remains `LIVE` (indicating device $v$ reported a false power failure or local sensor issue).
5. **Subtree Pruning**: Once a boundary is found at $v$, the entire downstream subtree of $v$ is marked as visited to avoid double-reporting downstream outages.

---

## 3. Incident Lifecycle & AI Summaries

```
[Telemetry: POWER_LOST] ──► [Localization] ──► [Outage Check] ──► [Create Incident (OPEN, PENDING)]
                                                                           │
                                                                           ▼
                                                                [AI Summary Generation]
                                                                           │
[Telemetry: POWER_RESTORED] ──────────────────────────────────► [Verify Incident (RESOLVED, VERIFIED)]
```

1. **Outage Check**: Before ticket creation, `OutageService.is_scheduled_outage` checks if an outage is pre-planned. Scheduled outages suppress ticket creation.
2. **Ticket Creation**: `TicketService` creates a new incident with status `OPEN` and verification status `PENDING`. Duplicate open tickets for the same boundary edge are ignored.
3. **Summary Generation**: `IncidentSummaryService.generate_summary()` is called once at incident creation. If `GEMINI_API_KEY` is configured, it calls **Google Gemini** (gemini-2.0-flash, JSON mode) to produce a structured 5-field operator report stored in the new `executive_summary`, `probable_root_cause`, `customer_impact`, `recommended_action`, `ai_priority` columns. If Gemini is unavailable or unconfigured, a deterministic template fills the existing `summary` column. Incident creation never fails regardless of AI availability.
4. **Restoration Verification**: When a `POWER_RESTORED` event arrives for a downstream pole, `TicketService` verifies whether the downstream pole is now energized. If confirmed, ticket status transitions to `RESOLVED` and verification status to `VERIFIED`.

---

## 4. Frontend Architecture

The frontend is a modern single-page application (SPA) built with React 19, Vite, and Tailwind CSS v4.

- **Routing**: `react-router-dom` v7 manages client-side routes (`/`, `/incidents`, `/telemetry`, `/network`, `/simulator`).
- **Data Fetching**: `@tanstack/react-query` handles caching, background refreshing, and mutation invalidation.
- **Map & Topology Visualization**: `react-leaflet` (React Leaflet) renders transformer topologies and pole locations on an interactive CartoDB Dark map with automatic bounds fitting (`fitBounds`), color-coded pole states (green = energized, red = de-energized), and connection types (solid blue = recorded, dashed amber = inferred).

---

## 5. AI Incident Analysis

### Design Principle

Gemini is used **exclusively as a post-localization explainer**. The localization engine (BFS traversal in `LocalizationService`) is the sole source of truth for fault type, location, and confidence. AI has no ability to influence these values — they are fully determined and committed to the database before Gemini is ever invoked.

This boundary is intentional and safety-critical: LLM outputs are non-deterministic and must not influence operational fault classification on an electrical grid.

### Call Path

```
TicketService.create_tickets()
    → incident row written to DB (fault_type, poles, confidence fixed)
    → IncidentSummaryService.generate_summary(incident_data)
          GEMINI_API_KEY set → Gemini API call (JSON mode, response_schema)
                             → structured fields written to incident row
          key absent / any failure → deterministic template summary
                                   → structured fields left NULL
```

### Structured Fields (incidents table)

| Column | Type | When populated |
|--------|------|----------------|
| `executive_summary` | String(500), nullable | Gemini success only |
| `probable_root_cause` | String(500), nullable | Gemini success only |
| `customer_impact` | String(500), nullable | Gemini success only |
| `recommended_action` | String(500), nullable | Gemini success only |
| `ai_priority` | String(20), nullable | Gemini success only |
| `summary` | String(1000), not null | Always (JSON or template) |

Fields are written once at creation — never on read. See [AI-WORKFLOW.md](AI-WORKFLOW.md) for full retry/fallback specification.

## Data Flow

```mermaid
graph TD
    Device[Pole Device] -->|POST /telemetry| TelemetryIngest[Telemetry Ingestion]
    TelemetryIngest -->|dedup / ordering check| TelemetryService[TelemetryService]
    TelemetryService -->|BFS / topology resolution| LocalizationService[LocalizationService]
    LocalizationService -->|dedup guard / ticket creation| TicketService[TicketService]
    TicketService -->|Gemini / fallback| IncidentSummaryService[IncidentSummaryService]
    IncidentSummaryService -->|Incident stored| DB[(PostgreSQL)]
    DB -->|GET /incidents| API[API Endpoints]
    API --> Frontend[Frontend Dashboard / Network / Incidents]
    Frontend --> Operator[Operator]
```

## API Surface

| Method | Path | Purpose | Request Shape | Response Shape |
|---|---|---|---|---|
| GET | `/incidents/` | List all incidents | `status`, `transformer_id` (query) | `list[IncidentResponse]` |
| PATCH | `/incidents/{incident_id}/status` | Manual status update | `IncidentStatusUpdate` | `IncidentResponse` |
| POST | `/network/generate` | Generate synthetic network | `NetworkGenerationRequest` | Success message |
| GET | `/network/transformers` | List transformers | (none) | `list[TransformerResponse]` |
| GET | `/network/{transformer_id}` | Get specific network detail | (none) | `NetworkDetailResponse` |
| GET | `/scheduled-outages/` | List scheduled outages | `from`, `to` (query) | `list[ScheduledOutageResponse]` |
| POST | `/simulate/span-fault` | Simulate span fault | `SpanFaultRequest` | Simulator result |
| POST | `/simulate/restore` | Simulate power restoration | `RestoreRequest` | Simulator result |
| POST | `/simulate/device-failure` | Simulate device failure | `DeviceFailureRequest` | Simulator result |
| POST | `/simulate/duplicate-telemetry` | Simulate dup. telemetry | `DuplicateTelemetryRequest` | Simulator result |
| POST | `/simulate/out-of-order-telemetry` | Simulate out of order telemetry | `OutOfOrderTelemetryRequest` | Simulator result |
| POST | `/simulate/dt-fault` | Simulate transformer fault | `DtFaultRequest` | Simulator result |
| POST | `/simulate/feeder-fault` | Simulate feeder fault | `FeederFaultRequest` | Simulator result |
| GET | `/stats/` | Get dashboard aggregate statistics | (none) | Aggregate stat counters |
| POST | `/telemetry/` | Receive telemetry event | `TelemetryRequest` | Processing status / result |
| GET | `/telemetry/latest` | Latest telemetry records | (none) | `list[TelemetryResponse]` |

## Noise Handling

Propel Grid is designed to handle messy real-world data gracefully:

- **Duplicate Telemetry**: Detected and rejected via a sequence-based check in `TelemetryService`. Each incoming message's `sequence_number` is checked against the last processed sequence for that device. If it's less than or equal, the message is dropped.
- **Out-of-Order / Stale Telemetry**: The system explicitly handles stale 'restore' messages so they don't overwrite a newer 'fault' state (stale-restore-doesn't-win logic). Telemetry timestamps are the source of truth, not ingestion time.
- **Clock Skew Tolerance**: The system tolerates minor clock drift across devices by grouping events that happen near each other in time, mitigating out-of-order evaluation during BFS localization.
- **Dead Sensor vs. Real Outage**: `LocalizationService` distinguishes between a single device going dark and a true span fault. If a pole goes offline but its downstream children still report active power, it is flagged as a `DEVICE_FAILURE`. If downstream children also lose power, it is a `SPAN_FAULT`.

## UI Reasoning

- **First View (Dashboard stats + Top Status Bar)**: The operator's immediate need is the fastest read of network health. Aggregated statistics and a global status bar give an instant answer to "is the grid stable?" before digging into specifics.
- **Deliberately Excluded**: Complex features like crew routing, advanced authentication, and work-order integration were actively omitted. Building these would detract from the core focus of fault localization and algorithmic correctness.
- **Trade-offs (Ticket Lifecycle Collapsing)**: The incident lifecycle collapses some granular states (e.g., separating "truck dispatched" from "crew assigned"). Reviewers might disagree with this simplification, but it correctly mirrors the limited telemetry available and reduces operator fatigue by keeping the UI focused on actionable transitions.
