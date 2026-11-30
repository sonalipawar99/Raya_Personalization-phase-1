# scorer.py

import re


def tokenize(text: str):

    text = text.lower()

    words = re.findall(r"[a-z0-9]+", text)

    return set(words)


def similarity(query: str, example: str) -> float:
    """
    Simple deterministic similarity score.

    Score =
        common words
        ------------------------
        total example words
    """

    q = tokenize(query)

    e = tokenize(example)

    if not e:
        return 0.0

    common = len(q & e)

    return common / len(e)