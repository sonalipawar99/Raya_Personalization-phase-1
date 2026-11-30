from raya_core import orchestrator

print("\n" + "=" * 60)
print(" RAYA COMPANION - CONTROLLED FALLBACK TEST")
print("=" * 60)

pipeline_calls = []

# Keep the original Pipeline function
original_pipeline = orchestrator.run_pipeline
original_local = orchestrator.ask_local


def simulate_local_failure(query):
    print("[TEST] Simulating Local LLM failure...")
    return "[local_error] Simulated timeout for fallback testing."


def track_pipeline(query, db_file, intents):
    print("[TEST] Pipeline fallback was triggered.")
    pipeline_calls.append(query)
    return original_pipeline(query, db_file, intents)


try:
    # Simulate a Local LLM failure only for this test
    orchestrator.ask_local = simulate_local_failure

    # Track whether the real Pipeline is called
    orchestrator.run_pipeline = track_pipeline

    result = orchestrator.ask_raya(
        "What is the capital of India?"
    )

    print("\n--- TEST RESULT ---")
    print("Pipeline called:", bool(pipeline_calls))
    print("Response:", getattr(result, "text", result))
    print("Sources:", getattr(result, "sources", "Not available"))

    if pipeline_calls:
        print("\nPASS: Pipeline was triggered after simulated LLM failure.")
    else:
        print("\nFAIL: Pipeline was not triggered.")

finally:
    # Restore the original functions
    orchestrator.ask_local = original_local
    orchestrator.run_pipeline = original_pipeline

print("\nOriginal functions restored.")
print("=" * 60)