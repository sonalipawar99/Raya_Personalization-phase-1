# pipeline.py - robust, unified pipeline

import re
from typing import List, Tuple, Optional

from raya_core import qa_engine
from raya_core.custom_db import query_local_db
from raya_core.source_news_topic import search_topic_news
from raya_core.source_arxiv import search_arxiv
from raya_core.aggregator import aggregate
from raya_core.question_classifier import QuestionType


Candidate = Tuple[str, str, float, Optional[dict]]


try:
    from rapidfuzz import fuzz
except ImportError:
    fuzz = None


# ---------------- utilities ----------------

def _normalize(q: str) -> str:
    if not q:
        return ""

    q = q.lower().strip()
    q = re.sub(r"[^\w\s]", "", q)
    q = re.sub(r"\s+", " ", q)

    return q


def _fuzzy_match_score(a: str, b: str) -> float:
    if not a or not b or not fuzz:
        return 0.0

    return fuzz.ratio(a, b) / 100.0


def _contains_any(query: str, keywords: tuple) -> bool:
    q = query.lower()
    return any(word in q for word in keywords)


# ---------------- collect candidates ----------------

def _collect_candidates(
    user_text: str,
    db_file: str,
    intents: dict
) -> List[Candidate]:

    candidates: List[Candidate] = []
    q = user_text
    lower_q = q.lower()

    question_type = (
        intents.get("question_type")
        if isinstance(intents, dict)
        else None
    )

    # 1. QA Engine
    # Supports factual, historical and explanation queries.

    qa_allowed_types = (
        QuestionType.FACT_DEFINITION,
        QuestionType.HISTORICAL,
        QuestionType.EXPLANATION,
    )

    if question_type in qa_allowed_types:
        try:
            print(
                f"[Pipeline] QA enabled for "
                f"{question_type.name}"
            )

            qa_res = qa_engine.answer_question(q)

            if (
                qa_res
                and hasattr(qa_res, "answer")
                and isinstance(qa_res.answer, str)
                and qa_res.answer.strip()
            ):
                candidates.append(
                    (
                        "qa",
                        qa_res.answer,
                        getattr(qa_res, "confidence", None) or 0.5,
                        {
                            "source_type": getattr(
                                qa_res,
                                "source_type",
                                "unknown"
                            )
                        },
                    )
                )

        except Exception as error:
            print(f"[Pipeline] QA Engine error: {error}")

    else:
        print(
            f"[Pipeline] QA not applicable for "
            f"{getattr(question_type, 'name', question_type)}"
        )

    # 2. Local Database

    try:
        local = query_local_db(db_file, q)

        if local:
            candidates.append(
                ("custom_db", local, 0.9, None)
            )

    except Exception as error:
        print(f"[Pipeline] Local DB error: {error}")

    # 3. News Handler

    news_query = (
        question_type == QuestionType.NEWS
        or _contains_any(
            lower_q,
            (
                "news",
                "headlines",
                "breaking",
                "latest",
            )
        )
    )

    if news_query:
        try:
            print("[Pipeline] Calling News Handler")

            news_hits = search_topic_news(q)

            if news_hits:
                if isinstance(news_hits, list):
                    news_text = "\n".join(
                        str(item) for item in news_hits[:6]
                    )
                else:
                    news_text = str(news_hits)

                if news_text.strip():
                    candidates.append(
                        ("news", news_text, 0.75, None)
                    )

        except Exception as error:
            print(f"[Pipeline] News error: {error}")

    # 4. ArXiv Research Handler

    research_query = (
        question_type == QuestionType.RESEARCH
        or _contains_any(
            lower_q,
            (
                "research",
                "research paper",
                "research papers",
                "academic paper",
                "scientific study",
                "arxiv",
                "journal paper",
            )
        )
    )

    if research_query:
        try:
            print("[Pipeline] Calling ArXiv Research Handler")

            arxiv_results = search_arxiv(
                q,
                max_results=3
            )

            if arxiv_results:
                if isinstance(arxiv_results, list):
                    arxiv_text = "\n".join(
                        str(item) for item in arxiv_results
                    )
                else:
                    arxiv_text = str(arxiv_results)

                if arxiv_text.strip():
                    candidates.append(
                        ("arxiv", arxiv_text, 0.75, None)
                    )

        except Exception as error:
            print(f"[Pipeline] ArXiv error: {error}")

    return candidates


# ---------------- scoring & selection ----------------

def _score_and_select(
    candidates: List[Candidate]
) -> Tuple[Optional[Candidate], List[Candidate]]:

    if not candidates:
        return None, []

    scored = []

    for src, ans, conf, meta in candidates:

        if not isinstance(ans, str) or not ans.strip():
            continue

        score = (conf or 0.5) * min(
            len(ans) / 100,
            3.0
        )

        scored.append(
            (src, ans, conf, meta, score)
        )

    if not scored:
        return None, []

    scored.sort(
        key=lambda item: item[4],
        reverse=True
    )

    best = scored[0][:4]
    extras = [
        item[:4] for item in scored[1:]
    ]

    return best, extras


# ---------------- main pipeline ----------------

def run_pipeline(
    user_text: str,
    db_file: str,
    intents: dict
) -> Tuple[str, dict]:

    candidates = _collect_candidates(
        user_text,
        db_file,
        intents
    )

    best, extras = _score_and_select(candidates)

    if not best:
        metadata = {
            "candidates": [],
            "best_source": None,
        }

        print("[Pipeline] No usable candidates found")

        return "", metadata

    best_pair = (
        best[0],
        best[1]
    )

    extras_pairs = [
        (src, ans)
        for src, ans, *_ in extras
    ]

    try:
        final = aggregate(
            best_pair,
            extras_pairs
        )

    except Exception as error:
        print(f"[Pipeline] Aggregator error: {error}")
        final = best[1]

    metadata = {
        "candidates": [
            (candidate[0], candidate[2])
            for candidate in candidates
        ],
        "best_source": best[0],
    }

    print(
        f"[Pipeline] Selected source: {best[0]}"
    )

    return final or "", metadata
