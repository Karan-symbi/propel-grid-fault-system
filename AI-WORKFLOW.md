# AI Workflow Documentation

## 1. Overview

Propel Grid uses Google Gemini **only as a post-localization explainer** — never as a fault detector. The boundary between the deterministic engine and AI is intentional and load-bearing.

---

## 2. The Hard Boundary: Localization vs. Explanation

### Deterministic Localization Engine (LocalizationService)
- **BFS graph traversal** over the pole/transformer topology.
- Sole source of truth for: fault location (upstream/downstream pole boundary), fault type (SPAN_FAULT / DEVICE_FAILURE / DT_FAULT / FEEDER_FAULT), and confidence score.
- Runs synchronously, in-process, with no external dependencies.
- **Cannot be overridden or influenced by AI.** This is intentional: a safety-critical system must never have its fault classification subject to LLM non-determinism.

### Gemini (IncidentSummaryService)
- Called **once, after** the localization engine has already produced a complete, committed `Incident` row.
- Receives the localized fault data as structured input and returns an operator-readable report.
- **Cannot and does not** influence fault_type, upstream/downstream poles, or confidence — these are fixed before Gemini is ever called.
- If Gemini is unavailable, misconfigured, or returns unexpected output, a deterministic fallback summary is used instead. The incident is created identically either way.

---

## 3. Exact Call Behaviour

```
Telemetry arrives
    → TelemetryService.process_telemetry()
        → LocalizationService.localize()       # BFS, deterministic
            → TicketService.create_tickets()   # writes Incident row to DB
                → IncidentSummaryService.generate_summary()  # AI call
                    ├─ GEMINI_API_KEY set?
                    │    YES → _llm_summary()
                    │           → google-genai client.models.generate_content()
                    │           → JSON mode + response_schema (5-field object)
                    │           → stores structured fields on Incident row
                    │    NO  → RuntimeError → except → _fallback_summary()
                    └─ ANY exception (API down, bad key, timeout, parse error)
                              → _fallback_summary() → plain-text summary only
```

**Retry policy:** Up to 2 retries with exponential backoff (1 s → 2 s). After 3 failed attempts the exception propagates to `generate_summary`'s bare `except`, which calls `_fallback_summary`. Total maximum additional latency per incident creation: ~7 s in the worst case (3 attempts × avg ~2 s + 3 s backoff).

---

## 4. Structured Output Schema

Gemini is prompted with `response_mime_type="application/json"` and a strict `response_schema`:

```json
{
  "executive_summary":   "string (≤40 words)",
  "probable_root_cause": "string (≤40 words)",
  "customer_impact":     "string (≤30 words)",
  "recommended_action":  "string (≤30 words)",
  "priority":            "Low | Medium | High | Critical"
}
```

The model is instructed to use **only values present in the input** — it cannot invent pole IDs, transformer ratings, or customer counts. The input includes: fault_type, dt_id, feeder_id, upstream/downstream pole, confidence, topology_source, households_served, timestamp, verification_status.

---

## 5. Storage

Five new nullable columns on the `incidents` table store the structured output:
`executive_summary`, `probable_root_cause`, `customer_impact`, `recommended_action`, `ai_priority`.

The existing `summary` column is retained as the flat-text fallback column. When Gemini succeeds, `summary` also stores the raw JSON string (for backwards-compat with any code that reads only `summary`). When Gemini fails, `summary` holds the deterministic template and the five structured columns are `NULL`.

**AI fields are stored once at incident creation time.** They are never regenerated on `GET /incidents` or frontend page refresh. This means:
- No API cost on reads — only on incident creation.
- One Gemini call per incident, ever.
- Estimated cost: ~$0.00003–0.00010 per incident at current Gemini Flash pricing.

---

## 6. Fallback Behaviour When Gemini Is Unavailable

| Condition | Result |
|---|---|
| `GEMINI_API_KEY` not set | Deterministic summary, structured fields `NULL` |
| API key invalid / revoked | Log warning, deterministic summary, structured fields `NULL` |
| Network timeout / rate limit | 2 retries, then deterministic summary, structured fields `NULL` |
| Malformed JSON from model | `json.JSONDecodeError` → caught → deterministic summary |
| All of the above | Incident created normally — no user-visible error |

---

## 7. Frontend Rendering

`Incidents.tsx` — `AiSummaryCard` component:
- **Structured fields present** → expandable card with Priority badge + 4 labeled sections.
- **Structured fields null** (fallback) → shows the plain `summary` string under the same "🤖 AI Incident Analysis" header.
- **No broken layout in either case.** The frontend never calls any AI endpoint.

---

## 8. Security

- `GEMINI_API_KEY` is loaded from the environment / `.env` file only.
- It is never committed to the repository, never returned in any API response, and never logged (only the exception type/message is logged, not the key itself).
- The `.env.example` file contains `GEMINI_API_KEY=` (blank) as a documentation placeholder.
