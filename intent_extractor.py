import re


# --------------------------------------------------
# Intent Patterns
# --------------------------------------------------

INTENT_PATTERNS = {
    "identity": [
        r"\bwho are you\b",
        r"\babout yourself\b",
        r"\bwho made you\b",
        r"\byour version\b",
        r"\bwhat can you do\b",
    ],

    "greeting": [
        r"^(hi|hii|hello|hey|good morning|good afternoon|good evening)[!.?,\s]*$",
        r"\b(good morning|good afternoon|good evening)\b",
    ],

    "social": [
        r"^how are you[!.?,\s]*$",
        r"^how are you doing[!.?,\s]*$",
        r"^how is your day[!.?,\s]*$",
        r"^what's up[!.?,\s]*$",
        r"^thanks[!.?,\s]*$",
        r"^thank you[!.?,\s]*$",
        r"^good night[!.?,\s]*$",
    ],

    "calculate": [
        r"\bcalculate\b",
        r"\bsolve\b",
        r"\bwhat is\b.*\d.*(?:\+|-|\*|/|%|\bdivided\b|\bmultiplied\b|\bplus\b|\bminus\b|\bpower\b|\bsquare root\b)",
        r"\b\d+(?:\.\d+)?\s*(?:\+|-|\*|/|%|\^)\s*-?\d+(?:\.\d+)?\b",
        r"\b(?:square root|raised to (?:the )?power|divided by|multiplied by|percentage|percent of)\b",
        r"\b\d+\s*%?\s*of\s*-?\d+\b",
    ],

    "search_news": [
        r"\blatest\b",
        r"\bnews\b",
        r"\bheadlines?\b",
    ],

    "forecast": [
        r"\bweather\b",
        r"\bforecast\b",
        r"\btomorrow\b",
        r"\bnext week\b",
    ],

    "compare": [
        r"\bcompare\b",
        r"\bcomparison\b",
        r"\bdifference\b",
        r"\bvs\b",
        r"\bversus\b",
    ],

    "explain": [
        r"\bexplain\b",
        r"\bwhat is\b",
        r"\bdefine\b",
        r"\bdescribe\b",
        r"\btell me about\b",
        r"\bwhat about\b",
    ],
}


# --------------------------------------------------
# Intent Extraction
# --------------------------------------------------

def extract_intent(query: str):
    """
    Returns:
        intent (str)
        confidence (float)
    """

    if not isinstance(query, str) or not query.strip():
        return "unknown", 0.0

    q = re.sub(r"\s+", " ", query.lower().strip())

    # Identity takes priority over general conversation.
    for pattern in INTENT_PATTERNS["identity"]:
        if re.search(pattern, q):
            return "identity", 1.0

    # Detect calculations before general explanations.
    for pattern in INTENT_PATTERNS["calculate"]:
        if re.search(pattern, q):
            return "calculate", 1.0

    # Basic social interactions.
    for intent in ("greeting", "social"):
        for pattern in INTENT_PATTERNS[intent]:
            if re.search(pattern, q):
                return intent, 1.0

    # Detect other intents.
    # Comparison takes priority over general explanation.
    for intent in (
        "compare",
        "search_news",
        "forecast",
        "explain",
    ):
        for pattern in INTENT_PATTERNS[intent]:
            if re.search(pattern, q):
                return intent, 1.0

    return "unknown", 0.0