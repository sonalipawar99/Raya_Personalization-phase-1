
import re


def normalize_math_input(text: str) -> str:
    """Convert human-style math into SymPy-compatible expressions."""

    if not isinstance(text, str):
        return ""

    q = text.lower().strip()

    # Remove common natural-language math prefixes
    q = re.sub(
        r"^(what is|what's|calculate|compute|solve)\s+",
        "",
        q,
    )

    # Remove trailing question marks
    q = q.rstrip("?").strip()

    # Convert word-based arithmetic into operators
    word_operations = [
        (r"\braised\s+to\s+(?:the\s+)?power(?:\s+of)?\b", "**"),
        (r"\bto\s+(?:the\s+)?power(?:\s+of)?\b", "**"),
        (r"\bpower\s+of\b", "**"),
        (r"\bdivided\s+by\b", "/"),
        (r"\bdivided\b", "/"),
        (r"\bmultiplied\s+by\b", "*"),
        (r"\bmultiplied\b", "*"),
        (r"\btimes\b", "*"),
        (r"\bplus\b", "+"),
        (r"\bminus\b", "-"),
        (r"\badded\s+to\b", "+"),
    ]

    for pattern, operator in word_operations:
        q = re.sub(pattern, operator, q)

    # Convert natural-language square root phrases
    q = re.sub(
        r"\b(?:the\s+)?square\s+root\s+of\s+(\d+(?:\.\d+)?)",
        r"sqrt(\1)",
        q,
    )

    # Convert ^ to **
    q = q.replace("^", "**")

    # Convert sqrt16 to sqrt(16)
    q = re.sub(
        r"\bsqrt\s*([0-9]+(?:\.[0-9]+)?)",
        r"sqrt(\1)",
        q,
    )

    # Normalize spaces
    q = re.sub(r"\s+", " ", q).strip()

    # Convert x2 to x*2
    q = re.sub(r"([a-z])(\d)", r"\1*\2", q)

    # Convert 5x to 5*x
    q = re.sub(r"(\d)([a-z])", r"\1*\2", q)

    # Convert 2(x+1) to 2*(x+1)
    q = re.sub(r"(\d)\(", r"\1*(", q)

    # Convert sinx, cosx, tanx, etc.
    q = re.sub(
        r"\b(sin|cos|tan|log|ln)\s*([a-z])\b",
        r"\1(\2)",
        q,
    )

    # Remove spaces between function names and parentheses
    q = re.sub(
        r"\b(sin|cos|tan|sqrt|log|ln)\s+\(",
        r"\1(",
        q,
    )

    # Convert degree-based trigonometry to radians
    def convert_degrees(match):
        func = match.group(1)
        value = match.group(2).strip()

        # Keep expressions containing variables or pi unchanged
        if "pi" in value or re.search(r"[a-z]", value):
            return f"{func}({value})"

        return f"{func}(({value})*pi/180)"

    q = re.sub(
        r"\b(sin|cos|tan)\(([^)]+)\)",
        convert_degrees,
        q,
    )

    return q
