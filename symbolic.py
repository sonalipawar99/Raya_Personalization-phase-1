
import re

from sympy import (
    symbols,
    diff,
    integrate,
    solve,
    simplify,
    expand,
    factor,
    limit,
    sin,
    cos,
    tan,
    log,
    sqrt,
    pi,
)

from sympy.parsing.sympy_parser import parse_expr

from .base_module import BaseMathModule
from ..utils.normalizer import normalize_math_input


# --------------------------------------------------
# VARIABLES AND ALLOWED SYMBOLS
# --------------------------------------------------

x, y, z = symbols("x y z")

allowed_symbols = {
    "x": x,
    "y": y,
    "z": z,
    "sin": sin,
    "cos": cos,
    "tan": tan,
    "log": log,
    "sqrt": sqrt,
    "pi": pi,
}


class SymbolicMathModule(BaseMathModule):

    name = "symbolic_math"

    def supports(self, query: str) -> bool:
        """Check whether the query is supported symbolic mathematics."""

        if not isinstance(query, str) or not query.strip():
            return False

        q = normalize_math_input(query).strip().lower()

        if not q:
            return False

        commands = (
            "differentiate",
            "integrate",
            "expand",
            "factor",
            "limit",
            "simplify",
            "solve",
        )

        if any(
            re.match(rf"^{re.escape(cmd)}\b", q)
            for cmd in commands
        ):
            return True

        has_function = bool(
            re.search(r"\b(sin|cos|tan|sqrt|log|pi)\b", q)
        )

        candidate = q

        for token in ("sin", "cos", "tan", "sqrt", "log", "ln", "pi"):
            candidate = re.sub(
                rf"\b{re.escape(token)}\b",
                "",
                candidate,
            )

        # Allow only valid-looking mathematical expression characters.
        if not re.fullmatch(
            r"[0-9xyz+\-*/().,^=%\s°]*",
            candidate,
        ):
            return False

        has_variable = bool(re.search(r"[xyz]", candidate))

        return (
            has_variable
            or has_function
            or "=" in candidate
        )

    def solve(self, query: str):
        """Solve a symbolic expression and return its result."""

        try:
            query = normalize_math_input(query)

            if not isinstance(query, str) or not query.strip():
                return None

            query = query.strip()

            # STEP 1: DIFFERENTIATE
            if query.startswith("differentiate"):
                expr = query[len("differentiate"):].strip()
                expr = parse_expr(expr, local_dict=allowed_symbols)
                return simplify(diff(expr))

            # STEP 2: INTEGRATE
            if query.startswith("integrate"):
                expr = query[len("integrate"):].strip()
                expr = parse_expr(expr, local_dict=allowed_symbols)
                return simplify(integrate(expr))

            # STEP 3: EXPAND
            if query.startswith("expand"):
                expr = query[len("expand"):].strip()
                expr = parse_expr(expr, local_dict=allowed_symbols)
                return expand(expr)

            # STEP 4: FACTOR
            if query.startswith("factor"):
                expr = query[len("factor"):].strip()
                expr = parse_expr(expr, local_dict=allowed_symbols)
                return factor(expr)

            # STEP 5: LIMIT
            if query.startswith("limit"):
                expr = query[len("limit"):].strip()
                expr = parse_expr(expr, local_dict=allowed_symbols)
                return limit(expr, x, 0)

            # STEP 6: SIMPLIFY
            if query.startswith("simplify"):
                expr = query[len("simplify"):].strip()
                expr = parse_expr(expr, local_dict=allowed_symbols)
                return simplify(expr)

            # STEP 7: SOLVE EQUATIONS
            if query.startswith("solve") or "=" in query:
                equation = query

                if query.startswith("solve"):
                    equation = query[len("solve"):].strip()

                if "=" not in equation:
                    return None

                left, right = equation.split("=", 1)

                left_expr = parse_expr(
                    left.strip(),
                    local_dict=allowed_symbols,
                )
                right_expr = parse_expr(
                    right.strip(),
                    local_dict=allowed_symbols,
                )

                eq = left_expr - right_expr
                variables = sorted(eq.free_symbols, key=str)

                if not variables:
                    return None

                variable = variables[0]
                solution = solve(eq, variable)

                return solution if solution else None

            # STEP 8: DEFAULT SYMBOLIC EXPRESSION
            expr = parse_expr(
                query,
                local_dict=allowed_symbols,
            )

            result = simplify(expr)

            if result.is_number:
                # Convert exact integers directly.
                if result.is_Integer:
                    return int(result)

                numeric_result = result.evalf()

                if numeric_result.is_finite:
                    # Convert values like 12.0 to 12.
                    if numeric_result == int(numeric_result):
                        return int(numeric_result)

                    return numeric_result

            return result

        except Exception as e:
            print("[Symbolic Solver Error]", e)
            return None
