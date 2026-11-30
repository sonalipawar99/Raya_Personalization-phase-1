# raya_core/understanding/meaning.py

from dataclasses import dataclass, field
from typing import List, Dict, Optional


@dataclass
class Understanding:

    # Original query
    raw_query: str

    # User goal
    intent: str = "unknown"

    # Things mentioned
    entities: List[str] = field(default_factory=list)

    # Important concepts
    concepts: List[str] = field(default_factory=list)

    # Topic of discussion
    domain: Optional[str] = None

    # Time awareness
    time_context: Optional[str] = None

    # Does this require reasoning?
    requires_reasoning: bool = False

    # Needs live data?
    requires_current_data: bool = False

    # Emotional tone
    sentiment: Optional[str] = None

    # Extra metadata
    metadata: Dict = field(default_factory=dict)

    # Confidence
    confidence: float = 0.0