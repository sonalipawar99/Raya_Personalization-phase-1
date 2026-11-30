import re
from raya_core.backend_cloud import ask_cloud

# DAY-3 HARD LOCK: Keep cloud disabled.
ENABLE_CLOUD = False


# Router keywords
CLOUD_KEYWORDS = {
    "code", "generate", "analysis", "research", "legal",
    "finance", "explain", "compare", "reason", "design"
}

LOCAL_KEYWORDS = {
    "personal", "remember", "recall", "my", "profile",
    "preference", "summarize", "embed", "summary"
}

CLOUD_MIN_LENGTH = 350


# Current date and time keywords
CURRENT_DATA_KEYWORDS = (
    "date",
    "today",
    "current time",
    "what time",
    "time now",
    "what is the time",
    "what is today's date",
    "what is today",
    "day today",
    "today's date",
)


def _is_future_year_query(query: str) -> bool:
    """Detect years from 2024 through 2039."""
    return bool(re.search(r"\b20(2[4-9]|3\d)\b", query))


def choose_model(user_query: str) -> str:
    """
    Choose a model or pipeline route.
    Cloud remains disabled while ENABLE_CLOUD is False.
    """
    q = (user_query or "").lower().strip()

    if not q:
        return "local"

    if _is_future_year_query(q):
        return "pipeline"

    if not ENABLE_CLOUD:
        return "local"

    if any(keyword in q for keyword in CLOUD_KEYWORDS):
        return "cloud"

    if any(keyword in q for keyword in LOCAL_KEYWORDS):
        return "local"

    if len(q) > CLOUD_MIN_LENGTH:
        return "cloud"

    return "local"


def _local_confidence(text: str) -> float:
    """Simple heuristic score, not a calibrated probability."""
    if not isinstance(text, str) or not text.strip():
        return 0.0

    if text.lower().startswith("[local error]"):
        return 0.0

    if len(text.strip()) < 40:
        return 0.2

    if "i don't know" in text.lower():
        return 0.3

    return 0.75


def route_by_query(query: str) -> str:
    """Classify the query for downstream routing."""
    q = (query or "").lower().strip()

    # Weather
    if any(k in q for k in ("weather", "forecast")):
        return "current_data"

    # News
    if any(k in q for k in ("news", "latest", "breaking")):
        return "news"

    # Research
    if any(k in q for k in ("research", "study", "paper", "arxiv")):
        return "research"

    # Current date and time
    if any(k in q for k in CURRENT_DATA_KEYWORDS):
        return "current_data"

    # Future year queries
    if _is_future_year_query(q):
        return "pipeline"

    return "fact"


def ask_via_router(
    prompt: str,
    fallback_to_cloud: bool = True
) -> dict:
    """
    Return routing metadata expected by the orchestrator.

    The orchestrator performs the actual math, local-model,
    current-data, news, Wikipedia, or pipeline work.
    """
    q = (prompt or "").strip()

    if not q:
        return {
            "model": "local",
            "route": "fact",
            "reason": "empty_query",
        }

    route = route_by_query(q)

    if route in ("current_data", "news", "research", "pipeline"):
        return {
            "model": "hybrid",
            "route": route,
            "reason": f"{route}_query",
        }

    # Keep existing local-only behavior for ordinary queries.
    return {
        "model": "local",
        "route": "fact",
        "reason": "intent_routed",
    }


print("[Router] Local-only mode active")
