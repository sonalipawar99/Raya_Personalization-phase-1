# raya_core/identity/matcher.py
import re
from difflib import SequenceMatcher

INTENTS = {
    "INTRODUCTION": [
        "who are you",
        "what are you",
        "are you raya",
        "introduce yourself",
        "tell me about yourself",
        "who r u",
        "who exactly are you",
        "what is raya",
        "what's raya",
        "who is raya",
        "tell me about raya",
        "explain raya",
        "what is raya companion",
        "introduce raya",
    ],

    "ABOUT": [
        "tell me about raya",
        "about raya",
        "what can you tell me about raya",
    ],

    "CREATOR": [
        "who created you",
        "who made you",
        "who is your creator",
    ],

    "MISSION": [
        "what is your mission",
        "what is your purpose",
    ],

    "VISION": [
        "what is your vision",
    ],

    "HELP": [
        "help me",
        "how can you help me",
        "what can you help with",
    ],

    "CAPABILITIES": [
        "what can you do",
        "what are your capabilities",
        "your features",
    ],

    "LIMITATIONS": [
        "what are your limitations",
        "what can't you do",
    ],

    "VERSION": [
        "what is your version",
        "which version are you",
    ],
}


def normalize_text(text):
    text = text.lower().strip()
    text = re.sub(r"[?!.,]+", "", text)
    text = re.sub(r"\s+", " ", text)
    return text


def detect_identity_intent(query):
    if not isinstance(query, str) or not query.strip():
        return None

    normalized_query = normalize_text(query)

    best_intent = None
    best_score = 0.0

    for intent, phrases in INTENTS.items():
        for phrase in phrases:
            normalized_phrase = normalize_text(phrase)

            score = SequenceMatcher(
                None,
                normalized_query,
                normalized_phrase
            ).ratio()

            if normalized_query == normalized_phrase:
                score = 1.0

            if score > best_score:
                best_score = score
                best_intent = intent

    if best_intent and best_score >= 0.45:
        return {
            "intent": best_intent,
            "score": best_score,
        }

    return None
