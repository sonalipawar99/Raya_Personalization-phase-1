import re
import random
import wikipedia
from typing import Optional
from datetime import datetime
from raya_core.local_model import ask_local
from raya_core.identity import get_identity_response
from config import WIKI_SENTENCES
from raya_core.cache import load_cache, save_cache, CACHE_ENABLED
from raya_core.pipeline import run_pipeline
from raya_core.aggregator import aggregate
from raya_core.base import EngineResult
from raya_core.router import ask_via_router
from raya_core.backend_cloud import ask_cloud
from raya_core.intent import detect_intents
from raya_core.validator import validate_answer, is_future_query
from raya_core.question_classifier import classify_question, QuestionType
from raya_core.math_engine import solve_math
from raya_core.understanding import build_understanding
from raya_core.local_model import ask_local

DEBUG = True

# --------------------------------------------------
# PERSISTENT CACHE
# --------------------------------------------------

_CACHE = load_cache() or {}

# --------------------------------------------------
# SHORT-TERM MATH MEMORY
# --------------------------------------------------

_LAST_MATH_EXPRESSION = None
_LAST_MATH_RESULT = None

# --------------------------------------------------
# SHORT-TERM CONVERSATION MEMORY
# --------------------------------------------------

_LAST_CONVERSATION_QUERY = None
_LAST_CONVERSATION_ANSWER = None

# --------------------------------------------------
# HELPERS
# --------------------------------------------------

COMMON_TYPOS = {
    " os ": " is ",
    " teh ": " the ",
    " wht ": " what ",
}


def _normalize_query(q: str) -> str:
    q = f" {q.lower()} "

    for k, v in COMMON_TYPOS.items():
        q = q.replace(k, v)

    return q.strip()


def _cache_key(q: str) -> str:
    q = q.strip().lower()
    q = re.sub(r"[^a-z0-9\s]", "", q)
    return " ".join(q.split())


def _is_raya_identity_query(query: str) -> bool:
    q = re.sub(r"[?!.,]+$", "", query.lower().strip())

    raya_patterns = (
        "what is raya",
        "what's raya",
        "who is raya",
        "tell me about raya",
        "explain raya",
        "what is raya companion",
        "introduce raya",
    )

    return q in raya_patterns


NEWS_WORDS = {
    "latest",
    "news",
    "current",
    "recent",
    "today",
    "update",
    "research",
    "study",
    "paper",
    "arxiv",
}


def _is_news_or_research(q: str) -> bool:
    q = q.lower()
    return any(w in q for w in NEWS_WORDS)


def _wiki_safe_query(q: str) -> str:
    q = q.lower()

    q = re.sub(
        r"\bwhat is\b|\bwho is\b|\bdefine\b",
        "",
        q,
    )

    q = re.sub(
        r"(latest|recent|current|new|research on)",
        "",
        q,
    )

    q = q.strip()

    if len(q) <= 5:
        q = q.upper()

    return q


def wiki_allowed(question_type: QuestionType) -> bool:
    return question_type in (
        QuestionType.FACT_DEFINITION,
        QuestionType.HISTORICAL,
    )


def _try_wikipedia(query: str) -> Optional[str]:
    if DEBUG:
        print(f"[Stage: Wikipedia] Searching for: {query}")

    try:
        result = wikipedia.summary(
            query,
            sentences=WIKI_SENTENCES,
        )

        irrelevant = [
            "film",
            "album",
            "song",
            "television",
            "episode",
            "novel",
            "fictional",
            "video game",
            "band",
            "movie",
        ]

        if any(k in result.lower() for k in irrelevant):
            if DEBUG:
                print("[Stage: Wikipedia] Irrelevant result rejected")

            return None

        if DEBUG:
            print(
                f"[Stage: Wikipedia] Accepted ({len(result)} chars)"
            )

        return result

    except Exception as e:
        if DEBUG:
            print(f"[Stage: Wikipedia] Error: {e}")

        return None


def _is_failed(text: Optional[str]) -> bool:
    if not text or not isinstance(text, str):
        return True

    t = text.lower()

    return (
        t.startswith("[local error]")
        or t.startswith("[local_error]")
        or t.startswith("[cloud disabled]")
        or "timeout" in t
        or "not running" in t
        or "i don't know" in t
    )

# --------------------------------------------------
# FOLLOW-UP QUESTION DETECTION
# --------------------------------------------------

def _is_followup_query(query: str) -> bool:
    q = query.lower().strip()

    followup_words = (
        "it",
        "that",
        "this",
        "them",
        "those",
    )

    followup_phrases = (
        "tell me more",
        "explain more",
        "give an example",
        "give me an example",
        "in simple words",
        "in simple terms",
        "why is that",
        "how does it work",
        "real-life example",
        "one example",
        "example of it",
        "why is it useful",
        "what are its uses",
        "what are the benefits",
        "how is it used",
        "where is it used",
        "who uses it",
    )

    return (
        any(
            re.search(rf"\b{word}\b", q)
            for word in followup_words
        )
        or any(
            phrase in q
            for phrase in followup_phrases
        )
    )


# --------------------------------------------------
# MAIN ENTRY
# --------------------------------------------------

def ask_raya(
    query: str,
    db_file: str = "custom_db.sqlite",
    intents: Optional[list] = None,
) -> EngineResult:

    global _LAST_MATH_EXPRESSION, _LAST_MATH_RESULT
    global _LAST_CONVERSATION_QUERY, _LAST_CONVERSATION_ANSWER

    query = (query or "").strip()

    if not query:
        return EngineResult(
            sources={"Fallback": True},
            text="Please enter a question.",
        )

    lower_q = query.lower()
    original_query = query

    
    # -----------------------------------------
    # FOLLOW-UP CONTEXT
    # -----------------------------------------

    print("### FOLLOW-UP BLOCK REACHED ###")

    is_followup = _is_followup_query(original_query)

    print("[DEBUG] Is follow-up:", is_followup)
    print("[DEBUG] Previous topic:", _LAST_CONVERSATION_QUERY)
    print("[DEBUG] Previous answer exists:", bool(_LAST_CONVERSATION_ANSWER))

    if (
        is_followup
        and _LAST_CONVERSATION_QUERY
        and _LAST_CONVERSATION_ANSWER
    ):
        followup_prompt = f"""
You are RAYA, a helpful AI assistant.

The user is continuing the previous conversation.

Previous topic:
{_LAST_CONVERSATION_QUERY}

Previous answer:
{_LAST_CONVERSATION_ANSWER}

New user question:
{original_query}

IMPORTANT:
- Understand the new question using the previous topic.
- Answer only about the previous topic.
- Give a direct and simple answer.
- Include a real-life example when requested.
- Never talk about yourself unless the user asks.
"""

        local_text = ask_local(followup_prompt)

        if (
            isinstance(local_text, str)
            and local_text.strip()
            and not local_text.lower().startswith("[local_error]")
        ):
            _LAST_CONVERSATION_ANSWER = local_text

            return EngineResult(
                sources={"Local LLM Context": True},
                text=local_text,
                confidence=0.9,
                meta={"handler": "followup_context"},
            )

    # -----------------------------------------
    # JOKE HANDLER
    # -----------------------------------------

    if lower_q.strip() in ("joke", "jokes"):
        jokes = [
            "Why did the Python programmer go hungry? Because his food was in bytes!",
            "I told my code to clean the house. Now my laptop is gone.",
        ]

        answer = random.choice(jokes)

        if DEBUG:
            print("[Orchestrator] Joke Handler matched")

        return EngineResult(
            sources={"Joke Handler": True},
            text=answer,
            confidence=1.0,
            meta={"handler": "joke"},
        )

    # -----------------------------------------
    # UNDERSTANDING LAYER
    # -----------------------------------------

    understanding = build_understanding(query)

    if DEBUG:
        print("\n[Understanding]")
        print(understanding)

    # -----------------------------------------
    # IDENTITY ENGINE
    # -----------------------------------------

    if (
        understanding.intent == "identity"
        or _is_raya_identity_query(query)
    ):
        identity_answer = get_identity_response(query)

        if identity_answer:
            if DEBUG:
                print("[Stage: Identity] Matched")

            return EngineResult(
                sources={"Identity": True},
                text=identity_answer,
            )

    # -----------------------------------------
    # BASIC SEMANTIC RESPONSES
    # -----------------------------------------

    if understanding.intent == "greeting":
        if DEBUG:
            print("[Stage: Semantic Understanding] Greeting matched")

        return EngineResult(
            sources={"Semantic Understanding": True},
            text="Hello! How can I help you today?",
        )

    if understanding.intent == "social":
        social_query = re.sub(
            r"[!.?,]+$", "", lower_q
        ).strip()

        if social_query in ("how are you", "how are you doing"):
            response = (
                "I'm doing well, thank you! How can I help you?"
            )
        elif social_query == "how is your day":
            response = (
                "My day is going well, thank you! How can I help you?"
            )
        elif social_query == "what's up":
            response = "I'm here and ready to help!"
        elif social_query in ("thanks", "thank you"):
            response = "You're welcome!"
        elif social_query == "good night":
            response = "Good night! Have a restful night."
        else:
            response = "Hello! How can I help you?"

        if DEBUG:
            print(
                "[Stage: Semantic Understanding] Social response matched"
            )

        return EngineResult(
            sources={"Semantic Understanding": True},
            text=response,
        )

    # -----------------------------------------
    # FOLLOW-UP MATH OPERATIONS
    # -----------------------------------------

    if _LAST_MATH_EXPRESSION:

        if "multiply it" in lower_q:
            answer = solve_math(
                f"({_LAST_MATH_EXPRESSION})*"
                f"({_LAST_MATH_EXPRESSION})"
            )

            if answer:
                _LAST_MATH_RESULT = answer

            return EngineResult(
                sources={"Math Memory": True},
                text=answer or "I couldn't calculate that.",
            )

        if "square it" in lower_q:
            answer = solve_math(
                f"({_LAST_MATH_EXPRESSION})^2"
            )

            if answer:
                _LAST_MATH_RESULT = answer

            return EngineResult(
                sources={"Math Memory": True},
                text=answer or "I couldn't calculate that.",
            )

        if "simplify it" in lower_q:
            answer = solve_math(_LAST_MATH_EXPRESSION)

            if answer:
                _LAST_MATH_RESULT = answer

            return EngineResult(
                sources={"Math Memory": True},
                text=answer or "I couldn't simplify that expression.",
            )

    # -----------------------------------------
    # INTENT DETECTION
    # -----------------------------------------

    detected_intents = list(detect_intents(query))

    if DEBUG:
        print(f"\n[Orchestrator] Query: '{query}'")

    # -----------------------------------------
    # QUESTION CLASSIFICATION
    # -----------------------------------------

    question_type = classify_question(query)

    if DEBUG:
        print(
            f"[Orchestrator] Question Type: {question_type.name}"
        )

    normalized = _normalize_query(query)
    key = _cache_key(normalized)

    final_text = None
    best_source = "Unknown"
    metadata = {}

    # -----------------------------------------
    # CACHE
    # -----------------------------------------

    if CACHE_ENABLED:
        cached = _CACHE.get(key)

        if isinstance(cached, dict):
            cached_text = cached.get("text")
            cached_source = cached.get("source", "Cache")

            if (
                isinstance(cached_text, str)
                and cached_text.strip()
                and not cached_text.lower().startswith(
                    "[cloud disabled]"
                )
            ):
                if DEBUG:
                    print("[Orchestrator] Using cache")

                return EngineResult(
                    sources={cached_source: True},
                    text=cached_text,
                    confidence=cached.get("confidence", 0.9),
                    meta={
                        **cached.get("meta", {}),
                        "cache": True,
                    },
                )

    # -----------------------------------------
    # ROUTER
    # -----------------------------------------

    router_result = ask_via_router(query)

    router_result["question_type"] = question_type

    model = router_result.get("model", "local")
    route = router_result.get("route", "fact")
    final_text = router_result.get("text")

    if DEBUG:
        print(f"[Router] Route: {route}")

    # -----------------------------------------
    # WIKIPEDIA CANDIDATE
    # -----------------------------------------

    wiki_candidate = None

    if route == "wiki_first" and wiki_allowed(question_type):
        wiki_candidate = _try_wikipedia(
            _wiki_safe_query(query)
        )

        if wiki_candidate:
            final_text = wiki_candidate
            best_source = "Wikipedia"

    # -----------------------------------------
    # MATH ENGINE
    # -----------------------------------------

    if question_type == QuestionType.MATH:

        if DEBUG:
            print("[Stage: Math Engine] Attempting structured solve")

        math_answer = solve_math(query)

        if math_answer:
            if DEBUG:
                print("[Stage: Math Engine] Solved")

            _LAST_MATH_EXPRESSION = query
            _LAST_MATH_RESULT = math_answer

            final_text = math_answer
            best_source = "Math Engine"

        elif DEBUG:
            print("[Math Engine] Could not solve, falling back")

        # -----------------------------------------
    # LOCAL LLM
    # -----------------------------------------

    if not final_text and route in ("local", "hybrid"):

        if DEBUG:
            print("[Stage: Local LLM] Generating")

        local_text = ask_local(query)

        if (
            isinstance(local_text, str)
            and local_text.strip()
            and not local_text.lower().startswith("[local error]")
            and not local_text.lower().startswith("[local_error]")
        ):
            final_text = local_text
            best_source = "Local LLM"

        if DEBUG:
            print("[Local Output]:", repr(local_text))
    # -----------------------------------------
    # WEATHER SAFETY CHECK
    # -----------------------------------------

    is_weather_query = (
        question_type == QuestionType.CURRENT_DATA
        and any(
            word in query.lower()
            for word in ("weather", "forecast", "temperature")
        )
    )

    if is_weather_query:
        final_text = (
            "I cannot verify live weather data right now. "
            "Please check a reliable weather service for the "
            "latest forecast for your location."
        )
        best_source = "Safe Fallback"

    # -----------------------------------------
    # CURRENT-DATA LOCATION CHECK
    # -----------------------------------------

    needs_location = (
        question_type == QuestionType.CURRENT_DATA
        and isinstance(final_text, str)
        and any(
            phrase in final_text.lower()
            for phrase in (
                "provide me with your location",
                "tell you the weather",
                "what city",
                "which city",
            )
        )
    )

    # -----------------------------------------
    # PIPELINE
    # -----------------------------------------

    if (
        (
            route == "hybrid"
            and not needs_location
            and not is_weather_query
        )
        or (
            _is_failed(final_text)
            and not needs_location
            and not is_weather_query
        )
    ) and best_source != "Wikipedia":

        try:
            if DEBUG:
                print("[Stage: Pipeline] Running")

            intents_dict = {
                "question_type": question_type
            }

            pipe_text, pipeline_metadata = run_pipeline(
                query,
                db_file,
                intents_dict,
            )

            if pipe_text:
                final_text = pipe_text
                best_source = "Pipeline"
                metadata = pipeline_metadata or {}

        except Exception as e:
            if DEBUG:
                print(f"[Stage: Pipeline] Error: {e}")

    # -----------------------------------------
    # CURRENT DATE / TIME HANDLER
    # -----------------------------------------

    if route == "current_data" and question_type == QuestionType.CURRENT_DATA:

        q = query.lower()

        asks_date = (
            "date" in q
            or "what day" in q
            or "which day" in q
        )
        asks_time = any(
            word in q
            for word in ("time", "clock")
        )

        now = datetime.now()

        parts = []

        if asks_date:
            parts.append(
                f"Today's date is {now.strftime('%Y-%m-%d')}."
            )

        if asks_time:
            parts.append(
                f"The current time is {now.strftime('%H:%M:%S')}."
            )

        if parts:
            final_text = " ".join(parts)
            best_source = "System Date/Time"

    # -----------------------------------------
    # WIKIPEDIA FALLBACK
    # -----------------------------------------

    if (
        _is_failed(final_text)
        and wiki_allowed(question_type)
        and not _is_news_or_research(query)
    ):

        if DEBUG:
            print("[Stage: Wikipedia] Trying fallback")

        wiki_text = _try_wikipedia(
            _wiki_safe_query(query)
        )

        if (
            wiki_text
            and validate_answer(
                query,
                "wikipedia",
                wiki_text,
            )
        ):
            final_text = wiki_text
            best_source = "Wikipedia"

    # -----------------------------------------
    # CLOUD LAST RESORT
    # -----------------------------------------

    if _is_failed(final_text) and best_source != "Wikipedia":

        cloud_text = ask_cloud(query)

        if (
            isinstance(cloud_text, str)
            and cloud_text.strip()
            and not cloud_text.lower().startswith(
                "[cloud disabled]"
            )
        ):
            final_text = cloud_text
            best_source = "Cloud LLM"

    # -----------------------------------------
    # FINAL GUARANTEE
    # -----------------------------------------

    if _is_failed(final_text):

        final_text = (
            "I couldn't retrieve a reliable answer right now. "
            "Please try again or provide more details."
        )

        best_source = "Safe Fallback"

    # -----------------------------------------
    # SAVE CACHE
    # -----------------------------------------

    if CACHE_ENABLED:
        _CACHE[key] = {
            "source": best_source,
            "text": final_text,
            "meta": metadata,
        }

        save_cache(_CACHE)

    if DEBUG:
        print(
            f"[Orchestrator] Final Source: {best_source}"
        )

    # -----------------------------------------
    # SAVE CONVERSATION CONTEXT
    # -----------------------------------------

    if final_text and isinstance(final_text, str):
        _LAST_CONVERSATION_QUERY = original_query
        _LAST_CONVERSATION_ANSWER = final_text


    # -----------------------------------------
    # FINAL RESPONSE
    # -----------------------------------------

    return EngineResult(
        sources={best_source: True},
        text=final_text,
        meta=metadata,
    )
