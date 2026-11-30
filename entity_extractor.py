# raya_core/understanding/entity_extractor.py

import re


# Known important terms (I'll grow this over time it might use: spaCy NER,Hugging Face NER models, Knowledge Graph lookup, RAYA's own memory, Domain-specific entity recognizers (agriculture, climate, energy, etc.))
KNOWN_ENTITIES = {

    "india",
    "china",
    "usa",
    "japan",

    "isro",
    "nasa",
    "spacex",

    "gdp",
    "ai",
    "python",
    "java",

    "weather",
    "rainfall",
    "temperature",

    "delhi",
    "kolkata",
    "mumbai",
    "bangalore",

}


def extract_entities(query: str):

    words = re.findall(r"[A-Za-z0-9]+", query.lower())

    entities = []

    for word in words:

        if word in KNOWN_ENTITIES:
            entities.append(word)

    return list(dict.fromkeys(entities))