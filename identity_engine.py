from .matcher import detect_identity_intent
from .responses import RESPONSES


def get_identity_response(query):

    result = detect_identity_intent(query)

    if not result:
        return None

    intent = result["intent"]

    score = result["score"]

    # Optional: reject weak matches
    if score < 0.45:
        return None

    return RESPONSES.get(intent)