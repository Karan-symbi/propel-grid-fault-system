import json
import logging
import time
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# JSON schema passed to Gemini as a response constraint.
# The model must return exactly this shape — no free-text, no markdown.
# ---------------------------------------------------------------------------
_GEMINI_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "executive_summary":   {"type": "string"},
        "probable_root_cause": {"type": "string"},
        "customer_impact":     {"type": "string"},
        "recommended_action":  {"type": "string"},
        "priority":            {"type": "string", "enum": ["Low", "Medium", "High", "Critical"]},
    },
    "required": [
        "executive_summary",
        "probable_root_cause",
        "customer_impact",
        "recommended_action",
        "priority",
    ],
}

_SYSTEM_PROMPT = (
    "You are an experienced electrical utility control room engineer. "
    "Generate a concise professional incident report for operators, based "
    "ONLY on the telemetry and localization data provided. "
    "Do not invent technical values not present in the input. "
    "Return ONLY valid JSON matching this exact shape: "
    "{executive_summary, probable_root_cause, customer_impact, "
    "recommended_action, priority}. "
    "Keep each field concise — executive_summary and probable_root_cause "
    "under 40 words each, customer_impact and recommended_action under "
    "30 words each. priority must be one of: Low, Medium, High, Critical."
)

_MAX_RETRIES = 2
_RETRY_BASE_DELAY = 1.0  # seconds; doubles each attempt


class IncidentSummaryService:
    """
    Generates an operator-friendly summary of an incident.

    IMPORTANT:
    This service NEVER performs fault localization.

    It only explains decisions that have already been made by the
    deterministic localization engine.

    The localization engine (LocalizationService / BFS traversal) is the
    sole source of fault location, fault type, and confidence.  Gemini is
    invoked ONLY post-localization to produce a human-readable report.

    Ticket creation must NEVER fail because summary generation fails.
    """

    def generate_summary(
        self,
        incident_data: dict[str, Any]
    ) -> str:

        try:
            return self._llm_summary(
                incident_data
            )

        except Exception:

            return self._fallback_summary(
                incident_data
            )

    # ==========================================================
    # Gemini structured-output call.
    # Raises on ANY failure so that generate_summary's existing
    # try/except correctly falls through to _fallback_summary.
    # Uses exponential backoff (max _MAX_RETRIES attempts).
    # ==========================================================

    def _llm_summary(
        self,
        incident_data: dict[str, Any]
    ) -> str:

        api_key = settings.GEMINI_API_KEY
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured.")

        try:
            from google import genai
            from google.genai import types as genai_types
        except ImportError as exc:
            raise RuntimeError(
                "google-genai package is not installed. "
                "Run: pip install google-genai"
            ) from exc

        client = genai.Client(api_key=api_key)

        # Build a structured context dict — never a bare string
        context = {
            "fault_type":           incident_data.get("fault_type"),
            "dt_id":                incident_data.get("dt_id"),
            "feeder_id":            incident_data.get("feeder_id"),
            "upstream_pole":        incident_data.get("upstream_pole"),
            "downstream_pole":      incident_data.get("downstream_pole"),
            "confidence":           incident_data.get("confidence"),
            "topology_source":      incident_data.get("topology_source"),
            "households_served":    incident_data.get("households_served"),
            "timestamp":            incident_data.get("timestamp"),
            "verification_status":  incident_data.get("verification_status"),
            "decision_source":      incident_data.get(
                "decision_source", "Deterministic localization engine"
            ),
        }
        user_message = (
            "Generate an incident report for the following grid event:\n"
            + json.dumps(context, default=str, indent=2)
        )

        last_exc: Exception | None = None
        for attempt in range(_MAX_RETRIES + 1):
            try:
                response = client.models.generate_content(
                    model="gemini-2.0-flash",
                    contents=user_message,
                    config=genai_types.GenerateContentConfig(
                        system_instruction=_SYSTEM_PROMPT,
                        response_mime_type="application/json",
                        response_schema=_GEMINI_RESPONSE_SCHEMA,
                        temperature=0.2,
                        max_output_tokens=400,
                    ),
                )
                raw = response.text
                parsed: dict = json.loads(raw)

                # Normalise priority to uppercase so frontend badge
                # lookup (LOW/MEDIUM/HIGH/CRITICAL) always works
                priority_raw = parsed.get("priority", "Medium")
                parsed["priority"] = priority_raw.upper()

                # Return a compact serialisation — stored in Incident.summary
                # (the flat fallback column) for backwards-compatibility.
                return json.dumps(parsed)

            except Exception as exc:
                last_exc = exc
                if attempt < _MAX_RETRIES:
                    delay = _RETRY_BASE_DELAY * (2 ** attempt)
                    logger.warning(
                        "Gemini call failed (attempt %d/%d): %s: %s — retrying in %.1fs",
                        attempt + 1, _MAX_RETRIES + 1,
                        type(exc).__name__, exc,
                        delay,
                    )
                    time.sleep(delay)
                else:
                    logger.error(
                        "Gemini call failed after %d attempts: %s: %s",
                        _MAX_RETRIES + 1, type(exc).__name__, exc,
                    )

        # Re-raise so generate_summary falls through to _fallback_summary
        assert last_exc is not None
        raise last_exc

    # ==========================================================
    # Deterministic fallback.
    # This guarantees ticket generation never depends on AI.
    # When this path fires, the structured AI fields on the
    # Incident row are left None; only Incident.summary is populated.
    # ==========================================================

    def _fallback_summary(
        self,
        incident_data: dict[str, Any]
    ) -> str:

        return (
            f"{incident_data.get('fault_type', 'Unknown fault')} detected "
            f"between {incident_data.get('upstream_pole', 'Unknown')} "
            f"and {incident_data.get('downstream_pole', 'Unknown')}. "
            f"Localization confidence: "
            f"{incident_data.get('confidence', 0.0):.2f}. "
            f"Topology source: "
            f"{incident_data.get('topology_source', 'unknown')}. "
            f"Decision source: "
            f"{incident_data.get('decision_source', 'Deterministic localization engine')}."
        )

 