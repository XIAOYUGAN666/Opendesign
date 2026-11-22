from dataclasses import dataclass


@dataclass(frozen=True)
class KnowledgeResearchLimits:
    api_timeout_seconds: float = 45.0
    max_visual_count: int = 3
    max_visual_bytes_each: int = 2_000_000
    max_visual_bytes_total: int = 6_000_000
    rounds: int = 120
    token_budget: int = 500_000
    investigation_seconds: float = 15 * 60
    finalization_seconds: float = 90
    delivery_tokens: int = 4000


LIMITS = KnowledgeResearchLimits()
