import re

from sympy import simplify
from sympy.core.numbers import Infinity, NegativeInfinity, NaN, ComplexInfinity
from sympy.parsing.sympy_parser import (
    parse_expr,
    standard_transformations,
    implicit_multiplication_application,
)

from ..utils.normalizer import normalize_math_input
from .base_module import BaseMathModule


transformations = standard_transformations + (
    implicit_multiplication_application,
)

ARITHMETIC_PATTERN = r"^[0-9\s.+\-*/()^]+$"


class ArithmeticModule(BaseMathModule):

    name = "arithmetic"

    def supports(self, query: str) -> bool:
        if not isinstance(query, str) or not query.strip():
            return False

        expression = normalize_math_input(query)

        return bool(re.fullmatch(ARITHMETIC_PATTERN, expression))

    def solve(self, query: str):
        result = solve_arithmetic(query)

        if result is None:
            return None

        return {"result": result}


def solve_arithmetic(query: str):
    try:
        expression = normalize_math_input(query)

        # Accept only basic arithmetic expressions.
        if not re.fullmatch(ARITHMETIC_PATTERN, expression):
            return None

        # Detect division by zero before evaluating.
        if re.search(r"/\s*0+(?:\.0+)?(?![\d.])", expression):
            return "Division by zero is undefined."

        result = parse_expr(
            expression,
            transformations=transformations,
        )

        result = simplify(result)

        # Reject symbolic or non-finite results.
        if not result.is_number or result.is_finite is not True:
            return None

        # Preserve exact integer results.
        if result.is_Integer:
            return int(result)

        numeric_result = float(result)

        if not __import__("math").isfinite(numeric_result):
            return None

        # Avoid outputs such as 25.0.
        if numeric_result.is_integer():
            return int(numeric_result)

        return numeric_result

    except (ValueError, TypeError, ArithmeticError, SyntaxError) as e:
        print("[Arithmetic Solver Error]", e)
        return None
    except Exception as e:
        print("[Arithmetic Solver Error]", e)
        return None


def normalize_expression(text: str):
    return normalize_math_input(text)
