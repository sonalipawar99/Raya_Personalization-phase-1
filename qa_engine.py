# qa_engine.py - RAYA QA Engine

import os
import re
import json
import difflib
import requests

print("[QA] LOADED FILE:", os.path.abspath(__file__))

from dataclasses import dataclass
from typing import Optional


DEBUG = os.getenv("RAYA_DEBUG", "1") == "1"


# ---------------- Cache ----------------

CACHE_FILE = os.path.join(
    os.path.dirname(os.path.dirname(__file__)),
    "final_raya_cache.json"
)

QA_CACHE = {}

if os.path.exists(CACHE_FILE):
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)

        if isinstance(data, dict):
            knowledge = data.get("knowledge", data)

            if isinstance(knowledge, dict):
                QA_CACHE = {
                    str(key).lower().strip(): value
                    for key, value in knowledge.items()
                    if isinstance(value, dict)
                }

    except (OSError, json.JSONDecodeError, TypeError) as error:
        if DEBUG:
            print(f"[QA] Cache loading failed: {error}")


# ---------------- Result Model ----------------

@dataclass
class QAResult:
    answer: Optional[str]
    source_type: str
    confidence: float = 0.7


# ---------------- Utilities ----------------

def normalize_query(query: str) -> str:

    query = (query or "").lower().strip()

    query = re.sub(
        r"^(what was|what is|what are|who is|who was|define|"
        r"tell me about|explain|describe|how old is)\s+",
        "",
        query
    )

    query = re.sub(r"^(a|an|the)\s+", "", query)

    # Remove simple-language instructions
    query = re.sub(
        r"\b(in simple words|in simple terms|in easy words|"
        r"in easy terms|in plain english|for beginners)\b",
        "",
        query
    )

    query = re.sub(
        r"\b(explain simply|describe simply|explain|please explain)\b",
        "",
        query
    )

    query = re.sub(r"\s+", " ", query)

    return query.strip(" ?.!,")


def _clean_text(text: str) -> str:

    if not isinstance(text, str):
        return ""

    return re.sub(r"<[^>]+>", " ", text).strip()


# ---------------- Cache Search ----------------

def search_cache(query: str) -> Optional[QAResult]:

    normalized = normalize_query(query)

    entry = QA_CACHE.get(normalized)

    if isinstance(entry, dict):

        answer = entry.get("summary") or entry.get("answer")

        if isinstance(answer, str) and answer.strip():

            return QAResult(
                answer.strip(),
                "cache",
                confidence=0.95
            )

    matches = difflib.get_close_matches(
        normalized,
        list(QA_CACHE.keys()),
        n=1,
        cutoff=0.7
    )

    if matches:

        entry = QA_CACHE.get(matches[0])

        if isinstance(entry, dict):

            answer = entry.get("summary") or entry.get("answer")

            if isinstance(answer, str) and answer.strip():

                if DEBUG:
                    print(f"[QA] Fuzzy cache match: {matches[0]}")

                return QAResult(
                    answer.strip(),
                    "cache",
                    confidence=0.9
                )

    return None


# ---------------- Wikipedia Search ----------------

def wiki_best_summary(
    query: str,
    max_pages: int = 5
) -> QAResult:

    api_url = "https://en.wikipedia.org/w/api.php"

    headers = {
        "User-Agent": "RAYA-Companion/1.0 (local testing)"
    }

    try:

        search_query = normalize_query(query)

        if not search_query:
            return QAResult(None, "wikipedia", 0.0)

        response = requests.get(
            api_url,
            params={
                "action": "query",
                "list": "search",
                "srsearch": search_query,
                "srlimit": max_pages,
                "format": "json"
            },
            headers=headers,
            timeout=15
        )

        response.raise_for_status()

        results = (
            response.json()
            .get("query", {})
            .get("search", [])
        )

        if not results:

            if DEBUG:
                print("[QA] Wikipedia returned no results.")

            return QAResult(None, "wikipedia", 0.0)

        blocked_terms = (
            "film",
            "movie",
            "soundtrack",
            "album",
            "song",
            "episode",
            "video game",
            "novel",
            "television series",
        )

        query_terms = set(
            re.findall(r"[a-z0-9]+", search_query)
        )

        ranked_results = []

        for item in results:

            title = item.get("title", "").strip()

            if not title:
                continue

            title_lower = title.lower()

            # Reject unrelated media articles
            if any(term in title_lower for term in blocked_terms):

                if DEBUG:
                    print(f"[QA] Rejected media result: {title}")

                continue

            title_terms = set(
                re.findall(r"[a-z0-9]+", title_lower)
            )

            overlap = len(query_terms & title_terms)

            score = overlap / max(len(query_terms), 1)

            # Exact phrase matching bonus
            normalized_query = search_query.lower().strip()

            if normalized_query == title_lower:
                score += 0.50

            elif normalized_query in title_lower:
                score += 0.35

            # Important topic words matching
            if len(query_terms & title_terms) >= 2:
                score += 0.20

            snippet = _clean_text(
                item.get("snippet", "")
            ).lower()

            if any(term in snippet for term in query_terms):
                score += 0.15

            ranked_results.append(
                (score, title)
            )

        ranked_results.sort(
            key=lambda item: item[0],
            reverse=True
        )

        if not ranked_results:

            if DEBUG:
                print("[QA] No suitable Wikipedia articles.")

            return QAResult(None, "wikipedia", 0.0)

        if DEBUG:
            print(
                f"[QA] Best Wikipedia match: "
                f"{ranked_results[0][1]} "
                f"(score={ranked_results[0][0]:.2f})"   
            )

        # Reject weak matches
        if ranked_results[0][0] < 0.45:

            if DEBUG:
                print("[QA] DEBUG SCORE:", ranked_results[0])
                print("[QA] Wikipedia relevance too low.")

            return QAResult(None, "wikipedia", 0.0)

        # Fetch summary of the best matching article
        for score, title in ranked_results:

            try:

                summary_response = requests.get(
                    api_url,
                    params={
                        "action": "query",
                        "prop": "extracts",
                        "exintro": "1",
                        "explaintext": "1",
                        "exsentences": "4",
                        "redirects": "1",
                        "titles": title,
                        "format": "json"
                    },
                    headers=headers,
                    timeout=15
                )

                summary_response.raise_for_status()

                pages = (
                    summary_response.json()
                    .get("query", {})
                    .get("pages", {})
                )

                for page in pages.values():

                    answer = page.get("extract", "").strip()

                    actual_title = page.get("title", title)

                    if not answer or "missing" in page:
                        continue

                    if DEBUG:
                        print(
                            f"[QA] Wikipedia selected: {actual_title} "
                            f"(relevance={score:.2f})"
                        )

                    confidence = min(
                        0.85,
                        0.55 + score * 0.30
                    )

                    return QAResult(
                        answer,
                        "wikipedia",
                        confidence
                    )

            except (
                requests.RequestException,
                ValueError,
                AttributeError
            ) as error:

                if DEBUG:
                    print(
                        f"[QA] Wikipedia summary failed "
                        f"for {title}: {error}"
                    )

        return QAResult(None, "wikipedia", 0.0)

    except (
        requests.RequestException,
        ValueError,
        AttributeError
    ) as error:

        if DEBUG:
            print(f"[QA] Wikipedia API failed: {error}")

        return QAResult(None, "wikipedia", 0.0)


# ---------------- Online Search ----------------

def search_online(query: str) -> QAResult:

    try:

        response = requests.get(
            "https://api.duckduckgo.com/",
            params={
                "q": query,
                "format": "json",
                "no_redirect": "1",
                "no_html": "1"
            },
            headers={
                "User-Agent": "RAYA-Companion/1.0 (local testing)"
            },
            timeout=10
        )

        response.raise_for_status()

        data = response.json()

        answer = (
            data.get("AbstractText")
            or data.get("Answer")
            or data.get("Heading")
        )

        if not answer:

            for topic in data.get("RelatedTopics", []):

                if not isinstance(topic, dict):
                    continue

                text = topic.get("Text")

                if isinstance(text, str) and text.strip():
                    answer = text
                    break

                for nested in topic.get("Topics", []):

                    if isinstance(nested, dict):

                        text = nested.get("Text")

                        if isinstance(text, str) and text.strip():
                            answer = text
                            break

                if answer:
                    break

        if isinstance(answer, str) and answer.strip():

            return QAResult(
                answer.strip(),
                "online",
                confidence=0.7
            )

    except (
        requests.RequestException,
        ValueError,
        AttributeError
    ) as error:

        if DEBUG:
            print(f"[QA] Online search failed: {error}")

    return QAResult(None, "online", confidence=0.0)


# ---------------- Local LLM Fallback ----------------

def llm_fallback(query: str) -> QAResult:

    try:

        from raya_core.local_llm import ask_local

        answer = ask_local(query)

        if (
            isinstance(answer, str)
            and answer.strip()
            and not answer.strip().lower().startswith("[local_error]")
            and not answer.strip().lower().startswith("[local error]")
        ):

            return QAResult(
                answer.strip(),
                "llm",
                confidence=0.65
            )

        if DEBUG:
            print(
                f"[QA] Local LLM returned no usable answer: {answer}"
            )

    except Exception as error:

        if DEBUG:
            print(f"[QA] LLM fallback failed: {error}")

    return QAResult(None, "llm", confidence=0.0)


# ---------------- Main QA Function ----------------

def answer_question(question: str) -> QAResult:

    if not isinstance(question, str) or not question.strip():

        return QAResult(
            "Please enter a question.",
            "fallback",
            confidence=0.0
        )

    # 1. Cache - immediate answer
    cache_answer = search_cache(question)

    if cache_answer and cache_answer.answer:

        if DEBUG:
            print("[QA] Selected: cache")

        return cache_answer

    # 2. Wikipedia - search multiple titles
    wiki_answer = wiki_best_summary(question, max_pages=5)

    if wiki_answer and wiki_answer.answer:

        if DEBUG:
            print("[QA] Selected: wikipedia")

        return wiki_answer

    # 3. Online Search
    online_answer = search_online(question)

    if online_answer and online_answer.answer:

        if DEBUG:
            print("[QA] Selected: online")

        return online_answer

    # 4. Local LLM - final fallback
    llm_answer = llm_fallback(question)

    if llm_answer and llm_answer.answer:

        if DEBUG:
            print("[QA] Selected: llm")

        return llm_answer

    if DEBUG:
        print("[QA] No usable answer from any source.")

    return QAResult(
        "Sorry, I couldn't find an answer.",
        "fallback",
        confidence=0.1
    )
