import compileall
import importlib
import traceback

print("\n" + "=" * 55)
print(" RAYA COMPANION V0.1 - STABILIZATION CHECK")
print("=" * 55)

results = []


def check(name, test_function):
    try:
        outcome = test_function()
        if outcome is False:
            raise AssertionError("Test returned False")
        results.append((name, "PASS"))
        print(f"[PASS] {name}")
    except Exception as error:
        results.append((name, "FAIL"))
        print(f"[FAIL] {name}: {error}")


# 1. Syntax verification
def test_syntax():
    success = compileall.compile_dir(
        "raya_core",
        quiet=1,
        force=True,
    )
    if not success:
        raise AssertionError("Python syntax error found")


check("Python syntax in raya_core", test_syntax)


# 2. Critical imports
def test_imports():
    modules = [
        "raya_core.aggregator",
        "raya_core.intent",
        "raya_core.question_classifier",
        "raya_core.understanding",
        "raya_core.pipeline",
        "raya_core.orchestrator",
    ]

    for module in modules:
        importlib.import_module(module)


check("Critical module imports", test_imports)


# 3. Question classification
def test_classification():
    from raya_core.question_classifier import (
        classify_question,
        QuestionType,
    )

    cases = [
        ("Compare Python and Java", QuestionType.COMPARISON),
        ("What is 25 + 17?", QuestionType.MATH),
        ("Hi", QuestionType.CONVERSATIONAL),
        ("Weather", QuestionType.CURRENT_DATA),
    ]

    for query, expected in cases:
        actual = classify_question(query)
        if actual != expected:
            raise AssertionError(
                f"{query!r}: expected {expected}, got {actual}"
            )


check("Question classification", test_classification)


# 4. Semantic understanding
def test_understanding():
    from raya_core.understanding import build_understanding

    cases = [
        ("Hi", "greeting"),
        ("How are you?", "social"),
        ("Who are you?", "identity"),
        ("What is 25 + 17?", "calculate"),
        ("Compare Python and Java", "compare"),
        ("Weather", "forecast"),
    ]

    for query, expected_intent in cases:
        result = build_understanding(query)
        actual_intent = getattr(result, "intent", None)

        if actual_intent != expected_intent:
            raise AssertionError(
                f"{query!r}: expected intent "
                f"{expected_intent!r}, got {actual_intent!r}"
            )


check("Semantic intent detection", test_understanding)


# 5. Failure detection
def test_failure_detection():
    from raya_core.orchestrator import _is_failed

    cases = [
        ("", True),
        ("[local_error] Ollama request timed out.", True),
        ("I don't know the answer.", True),
        ("The answer is 42.", False),
    ]

    for response, expected in cases:
        actual = _is_failed(response)
        if actual != expected:
            raise AssertionError(
                f"{response!r}: expected {expected}, got {actual}"
            )


check("Failure detection", test_failure_detection)


# 6. Final summary
print("\n" + "=" * 55)
print(" TEST SUMMARY")
print("=" * 55)

passed = sum(status == "PASS" for _, status in results)
failed = sum(status == "FAIL" for _, status in results)

for name, status in results:
    print(f"{status:6} | {name}")

print("-" * 55)
print(f"Total: {len(results)} | PASS: {passed} | FAIL: {failed}")

if failed:
    print("\nSome checks failed. Review the errors above.")
else:
    print("\nAll checks passed. Live end-to-end testing is still required.")

print("=" * 55)