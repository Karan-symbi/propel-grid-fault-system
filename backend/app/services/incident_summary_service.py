from typing import Any


class IncidentSummaryService:
    """
    Generates an operator-friendly summary of an incident.

    IMPORTANT:
    This service NEVER performs fault localization.

    It only explains decisions that have already been made by the
    deterministic localization engine.

    If an LLM is configured in the future, replace the
    _llm_summary() implementation only.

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
    # Placeholder for future Gemini/OpenAI integration.
    # Currently raises NotImplementedError so we automatically
    # exercise the deterministic fallback path.
    # ==========================================================

    def _llm_summary(
        self,
        incident_data: dict[str, Any]
    ) -> str:

        raise NotImplementedError(
            "LLM provider not configured."
        )

    # ==========================================================
    # Deterministic fallback.
    # This guarantees ticket generation never depends on AI.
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
 