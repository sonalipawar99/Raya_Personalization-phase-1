
import re

from .base_module import BaseMathModule
from .results import MathResult


def solve_percentage_of(query: str):
    """Calculate X percent of Y."""
    try:
        clean = query.replace(",", "").lower()

        match = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:%|percent)\s+of\s+(\d+(?:\.\d+)?)",
            clean,
        )

        if not match:
            return None

        percentage = float(match.group(1))
        number = float(match.group(2))
        result = (percentage / 100) * number

        return f"{percentage:g}% of {number:g} = {result:g}"

    except (ValueError, TypeError, ZeroDivisionError):
        return None


def solve_percentage_growth(query: str):
    """Calculate percentage growth from an initial value to a final value."""
    try:
        clean = query.replace(",", "")
        numbers = re.findall(r"\d+\.?\d*", clean)

        if len(numbers) != 2:
            return None

        initial = float(numbers[0])
        final = float(numbers[1])

        if initial == 0:
            return None

        growth = ((final - initial) / initial) * 100

        return (
            f"Initial value: {initial:g}\n"
            f"Final value: {final:g}\n"
            f"Percentage growth: {growth:.2f}%"
        )

    except (ValueError, TypeError, ZeroDivisionError):
        return None


class PercentageModule(BaseMathModule):

    def supports(self, query: str) -> bool:
        if not isinstance(query, str):
            return False

        q = query.lower()

        keywords = [
            "percent",
            "%",
            "increase",
            "decrease",
            "growth",
        ]

        return any(keyword in q for keyword in keywords)

    def solve(self, query: str) -> MathResult:
        # Handle "15% of 200" before percentage-growth queries.
        result = solve_percentage_of(query)

        if result is not None:
            return MathResult(
                value=None,
                explanation=result,
                metadata={"type": "percentage_of"},
            )

        # Preserve existing percentage-growth behavior.
        result = solve_percentage_growth(query)

        if result is None:
            return None

        return MathResult(
            value=None,
            explanation=result,
            metadata={"type": "percentage_growth"},
        )
