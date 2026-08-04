# DECISIONS.md

This document records the major engineering decisions made during development.
Entries are ordered newest first and include the alternatives considered, the
reasoning behind each decision, and assumptions where the assignment left room
for interpretation.

---

# 2026-08-04 — AI Used Only for Incident Summaries

## Chosen

Use Google Gemini only after fault localization to generate:

- Executive summary
- Probable root cause
- Customer impact
- Recommended action
- Priority

If the AI service is unavailable, the backend generates a deterministic text
summary instead.

## Rejected

Using AI to determine fault locations or confidence scores.

## Why

Fault localization is a deterministic engineering problem. The same telemetry
should always produce the same result. AI is valuable for improving operator
readability but should never influence operational decisions.

## Assumption

AI is an assistant for operators rather than part of the fault detection engine.

---

# 2026-08-04 — Automatic Resolution Through Telemetry

## Chosen

Incidents are automatically verified and resolved when downstream telemetry
confirms power restoration.

Manual status updates are limited to operational workflow
(ACKNOWLEDGED and CREW_ASSIGNED).

## Rejected

Allowing operators to manually mark incidents as resolved.

## Why

Resolution should represent actual restoration of service rather than manual
user input. Telemetry provides an objective source of truth.

---

# 2026-08-04 — Suppress Tickets During Scheduled Maintenance

## Chosen

Scheduled outage windows are checked before creating incident tickets.

Telemetry received during planned maintenance does not generate incidents.

## Rejected

Creating incidents for all power-loss events regardless of maintenance.

## Why

Planned maintenance is an expected operational event and should not create
false alarms or unnecessary operator workload.

## Assumption

Scheduled outage data is maintained correctly by the utility.

---

# 2026-08-03 — Support Both Recorded and Unknown Topology

## Chosen

Use recorded parent-child topology when available.

When topology is unavailable, infer pole ordering from network connectivity and
mark the localization confidence accordingly.

## Rejected

Ignoring transformers without recorded topology.

## Why

The assignment dataset intentionally contains incomplete topology information.
Supporting inferred topology provides significantly greater network coverage.

## Assumption

The supplied distribution network remains radial even when ordering information
is missing.

---

# 2026-08-03 — Rule-Based Confidence Scores

## Chosen

Confidence is calculated using deterministic rules based on topology quality,
fault type and available telemetry.

## Rejected

Random confidence values or AI-generated confidence estimates.

## Why

Confidence should reflect the reliability of available data rather than model
uncertainty.

---

# 2026-08-03 — Layered Backend Architecture

## Chosen

Separate the backend into:

- API Routes
- Services
- Repositories
- Database Models

## Rejected

Combining HTTP handling, database queries and business logic in the same layer.

## Why

Layer separation improves readability, unit testing and future maintenance.

---

# 2026-08-02 — Deterministic Fault Localization

## Chosen

Implement deterministic graph traversal to identify:

- Span faults
- Device failures
- Distribution transformer faults
- Feeder faults

## Rejected

Machine learning or probabilistic localization.

## Why

Localization must be explainable, repeatable and easily testable.

---

# 2026-08-02 — Prevent Duplicate Telemetry Processing

## Chosen

Track telemetry sequence numbers and reject duplicate events.

## Rejected

Processing every telemetry packet received.

## Why

IoT devices commonly retransmit identical messages. Processing duplicates would
create duplicate incidents and inaccurate statistics.

---

# 2026-08-02 — Reject Out-of-Order Telemetry

## Chosen

Ignore stale restore events that arrive after newer telemetry.

## Rejected

Updating pole state using message arrival order.

## Why

Network latency can reorder packets. Older events must not overwrite newer
system state.

---

# 2026-08-01 — One Ticket per Localized Fault

## Chosen

Generate one incident for each localized fault boundary rather than one ticket
per affected pole.

## Rejected

Creating a separate incident for every de-energized pole.

## Why

Operators require one actionable incident representing the actual fault rather
than multiple duplicate tickets for the same outage.

---

# 2026-08-01 — Docker-Based Deployment

## Chosen

Deploy the frontend, backend and PostgreSQL database using Docker Compose.

## Rejected

Manual installation and configuration of project dependencies.

## Why

Docker provides a reproducible environment and allows the complete application
to be started with a single command.

---

# Assumptions

The following assumptions were made where the assignment specification did not
define implementation details.

- Distribution feeders are radial and do not contain loops.
- Telemetry accurately represents pole energized state.
- Duplicate telemetry can be identified using sequence numbers.
- Scheduled outage data is trusted.
- AI failures must never affect localization or ticket creation.
- PostgreSQL is the primary persistence layer for the application.

---

# If I Had Two More Weeks

I would extend the project with:

- Alembic database migrations.
- Live MQTT/Kafka telemetry ingestion.
- GIS-based network visualisation.
- Crew dispatch and work-order management.
- Authentication and role-based access control.
- Historical outage analytics and reporting.
- Background AI processing using asynchronous workers.
- Performance testing with significantly larger network datasets.

---

# Known Limitations

- Confidence scores are heuristic rather than statistically calibrated.
- Inferred topology naturally produces lower localization confidence.
- AI summaries depend on external Gemini availability.
- The simulator models representative outage scenarios rather than every
  possible electrical failure.
- Database schema creation currently relies on SQLAlchemy metadata instead of
  versioned migrations.