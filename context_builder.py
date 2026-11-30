# raya_core/understanding/context_builder.py

from .meaning import Understanding
from .intent_extractor import extract_intent
from .entity_extractor import extract_entities


def build_understanding(query: str) -> Understanding:
    """
    Builds a structured Understanding object from a raw user query.
    This is the single entry point for the Understanding Layer.
    """

    # -----------------------------
    # Extract intent
    # -----------------------------
    intent, confidence = extract_intent(query)

    # -----------------------------
    # Extract entities
    # -----------------------------
    entities = extract_entities(query)

    # -----------------------------
    # Build Understanding object
    # -----------------------------
    understanding = Understanding(
        raw_query=query,
        intent=intent,
        entities=entities,
        confidence=confidence,
    )

    # -----------------------------
    # Infer extra attributes
    # -----------------------------

    q = query.lower()

    # Time context
    if "today" in q:
        understanding.time_context = "today"

    elif "tomorrow" in q:
        understanding.time_context = "tomorrow"

    elif "next week" in q:
        understanding.time_context = "next_week"

    elif "next month" in q:
        understanding.time_context = "next_month"

    elif "2047" in q:
        understanding.time_context = "2047"

    # Requires current/live information
    if understanding.intent in (
        "search_news",
        "forecast",
        "current_data",
    ):
        understanding.requires_current_data = True

    # Requires reasoning
    if understanding.intent in (
        "explain",
        "compare",
        "forecast",
        "predict",
    ):
        understanding.requires_reasoning = True

    # Detect domain (very basic v1)
    if any(e in entities for e in ["weather", "rainfall", "temperature"]):
        understanding.domain = "weather"

    elif any(e in entities for e in ["isro", "nasa", "spacex"]):
        understanding.domain = "space"

    elif any(e in entities for e in ["gdp"]):
        understanding.domain = "economics"

    elif any(e in entities for e in ["python", "java", "ai"]):
        understanding.domain = "technology"

    return understanding