from enum import Enum, auto
import re


class QuestionType(Enum):
    # Mathematics
    MATH = auto()

    # Knowledge
    FACT_DEFINITION = auto()
    HISTORICAL = auto()
    EXPLANATION = auto()
    COMPARISON = auto()

    # Time-sensitive
    NEWS = auto()
    CURRENT_DATA = auto()
    RESEARCH = auto()
    FORECAST = auto()
    FUTURE_DATA = auto()

    # System
    SYSTEM = auto()

    # Conversation
    CONVERSATIONAL = auto()
    OPINION = auto()

    UNKNOWN = auto()


# --------------------------------------------------
# PATTERNS
# --------------------------------------------------


SYMBOLIC_PATTERN = re.compile(
    r"""
    \b[a-zA-Z]\s*=\s*-?\d+(?:\.\d+)?\b
    |
    \b\d+(?:\.\d+)?\s*[a-zA-Z]\b
    |
    \b[a-zA-Z]\s*[+\-*/^=]\s*[a-zA-Z0-9]+\b
    """,
    re.VERBOSE,
)

MATH_PATTERN = re.compile(
    r"""
    \b\d+(?:,\d{3})*(?:\.\d+)?\s*
    [+\-*/^=]\s*
    -?\d+(?:,\d{3})*(?:\.\d+)?\b
    |
    \b(divided\s+by|multiplied\s+by|times|plus|minus|
       modulo|modulus|added\s+to|subtract(?:ed)?\s+from|
       multiplied|divided)\b
    |
    \b(calculate|compute|solve)\b
    |
    \b(square\s+root|root\s+of)\b
    |
    \b(sin|cos|tan|sqrt|log|ln)\s*\(
    |
    \b\d+(?:\.\d+)?\s*%
    """,
    re.VERBOSE | re.IGNORECASE,
)


# --------------------------------------------------
# KEYWORDS
# --------------------------------------------------

NEWS_WORDS = (
    "news",
    "headlines",
    "latest news",
    "breaking news",
    "today's news",
    "current news",
)

RESEARCH_WORDS = (
    "research",
    "research paper",
    "research papers",
    "arxiv",
    "journal paper",
    "academic paper",
    "scientific study",
    "research study",
)

WEATHER_WORDS = (
    "weather",
    "forecast",
    "temperature",
    "rainfall",
    "will it rain",
)

CURRENT_DATA_WORDS = (
    "current date",
    "today's date",
    "date today",
    "what date is it",
    "current time",
    "what time is it",
    "time now",
    "stock price",
    "exchange rate",
    "population today",
    "current gdp",
)

FACT_PREFIXES = (
    "what is",
    "what are",
    "who is",
    "who was",
    "define",
    "meaning of",
    "tell me about",
    "what was",
    "what were",
)

HISTORICAL_PREFIXES = (
    "who invented",
    "who discovered",
    "when did",
    "when was",
    "when were",
    "history of",
)

EXPLANATION_PREFIXES = (
    "explain",
    "how does",
    "how do",
    "how can",
    "why does",
    "why do",
    "why is",
    "why are",
    "describe",
)

COMPARISON_PREFIXES = (
    "difference between",
    "compare",
    "comparison of",
    "compare the",
    "vs",
    "versus",
)

OPINION_PREFIXES = (
    "best",
    "better",
    "should i",
    "which is better",
    "which is best",
    "what do you think",
)

CONVERSATIONAL_PREFIXES = (
    "hi",
    "hii",
    "hello",
    "hey",
    "good morning",
    "good afternoon",
    "good evening",
    "how are you",
    "how are you doing",
    "thanks",
    "thank you",
    "good night",
)

IDENTITY_PREFIXES = (
    "who are you",
    "introduce yourself",
    "what is your name",
)

SYSTEM_PREFIXES = (
    "version",
    "system status",
    "system information",
    "about raya",
    "raya version",
)

FORECAST_PREFIXES = (
    "forecast",
    "prediction",
    "predict",
    "future weather",
)

FUTURE_PREFIXES = (
    "will ",
    "next year",
    "future",
    "by 2030",
    "by 2050",
)


# --------------------------------------------------
# CLASSIFIER
# --------------------------------------------------

def classify_question(query: str) -> QuestionType:
    """Classify a user query into the appropriate question type."""

    if not isinstance(query, str) or not query.strip():
        return QuestionType.UNKNOWN

    q = re.sub(r"\s+", " ", query.lower().strip())
    q = re.sub(r"[?!.,]+$", "", q).strip()

    # 1. Explicit system identity
    if any(q.startswith(p) for p in IDENTITY_PREFIXES):
        return QuestionType.CONVERSATIONAL

    # 2. Research
    if any(word in q for word in RESEARCH_WORDS):
        return QuestionType.RESEARCH

    # 3. News
    if any(word in q for word in NEWS_WORDS):
        return QuestionType.NEWS

    # 4. Weather and forecasts
    if any(word in q for word in WEATHER_WORDS):
        if any(p in q for p in FORECAST_PREFIXES):
            return QuestionType.FORECAST
        return QuestionType.CURRENT_DATA

    # 5. Current date and time
    if (
        q in ("date", "time")
        or any(word in q for word in CURRENT_DATA_WORDS)
    ):
        return QuestionType.CURRENT_DATA

    # 6. Comparison
    if any(p in q for p in COMPARISON_PREFIXES):
        return QuestionType.COMPARISON

    # 7. Mathematics
    if MATH_PATTERN.search(q):
        return QuestionType.MATH

    if "%" in q or re.search(r"\bpercent(?:age)?\b", q):
        return QuestionType.MATH

    if re.search(r"\b\d+\s+to\s+\d+\b", q):
        return QuestionType.MATH

    if SYMBOLIC_PATTERN.search(q):
        return QuestionType.MATH

    # 8. Historical questions
    if any(q.startswith(p) for p in HISTORICAL_PREFIXES):
        return QuestionType.HISTORICAL

    # 9. Explanation questions
    if (
        any(q.startswith(p) for p in EXPLANATION_PREFIXES)
        or q.startswith("why ")
        or q.startswith("how ")
    ):
        return QuestionType.EXPLANATION

    # 10. Future data
    if any(p in q for p in FUTURE_PREFIXES):
        return QuestionType.FUTURE_DATA

    # 11. Forecast
    if any(p in q for p in FORECAST_PREFIXES):
        return QuestionType.FORECAST

    # 12. System
    if any(p in q for p in SYSTEM_PREFIXES):
        return QuestionType.SYSTEM

    # 13. Opinion
    if any(q.startswith(p) for p in OPINION_PREFIXES):
        return QuestionType.OPINION

    # 14. Conversation
    if any(q.startswith(p) for p in CONVERSATIONAL_PREFIXES):
        return QuestionType.CONVERSATIONAL

    
    # 15. General knowledge
    if any(q.startswith(p) for p in FACT_PREFIXES):
        return QuestionType.FACT_DEFINITION

    # 16. General questions
    if re.match(
        r"^(what|who|where|when|which|whom|whose)\b",
        q
    ):
        return QuestionType.FACT_DEFINITION

    if (
        q.startswith("tell me ")
        or q.startswith("can you tell me ")
        or q.startswith("give me information about ")
    ):
        return QuestionType.FACT_DEFINITION

    return QuestionType.UNKNOWN
