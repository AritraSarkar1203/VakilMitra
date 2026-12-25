"""Resource selector for VAIDH's 8 NLP units and 2 RAG profiles."""

from typing import Dict, List, Tuple
from core.models import TraceEvent


class ResourceSelector:
    """Selects only the relevant supplied NLP units and retrieval profiles for a task."""

    UNIT_KEYWORDS: Dict[str, List[str]] = {
        "metadata": ["case", "court", "date", "party", "metadata", "brief", "matter"],
        "document_type": ["type", "order", "judgment", "classification"],
        "ner": ["entity", "entities", "person", "organisation", "amount", "invoice"],
        "citations": ["citation", "precedent", "authority", "case law", "judgment"],
        "rhetorical_roles": ["argument", "ruling", "facts", "analysis", "role"],
        "extractive_summaries": ["summary", "key passage", "extract", "brief"],
        "abstractive_summaries": ["overview", "summary", "claim", "brief"],
        "conclusions": ["conclusion", "disposition", "outcome", "decision"],
    }

    @classmethod
    def select_resources(
        cls, goal: str, max_units: int = 4
    ) -> Tuple[List[str], TraceEvent]:
        """Select relevant NLP units based on the goal and emit a TraceEvent."""
        goal_lower = goal.lower()
        scored: List[Tuple[int, str]] = []
        for unit_id, keywords in cls.UNIT_KEYWORDS.items():
            score = sum(1 for kw in keywords if kw in goal_lower)
            if score > 0:
                scored.append((score, unit_id))

        scored.sort(key=lambda x: (-x[0], x[1]))
        selected = [u for _, u in scored[:max_units]]
        if not selected:
            selected = ["metadata", "extractive_summaries"]

        trace = TraceEvent(
            step="resource_selection",
            component="ResourceSelector",
            action="select_units",
            status="completed",
            details={"selected_units": selected, "goal_snippet": goal[:80]},
        )
        return selected, trace
