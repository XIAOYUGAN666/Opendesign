from __future__ import annotations

import os
from dataclasses import dataclass


MODEL_ID = "deepseek-v4-flash"
EMBEDDING_MODEL_ID = "text-embedding-3-small"
EMBEDDING_DIMENSION = 1536
MODEL_TIMEOUT_SECONDS = 60.0
MODEL_MAX_RETRIES = 1
MODEL_MAX_TOKENS = 4096
NEO4J_TIMEOUT_SECONDS = 30
RUN_DEADLINE_SECONDS = 180
RETRIEVER_K = 5
EFFECTIVE_SEARCH_RATIO = 5
CYPHER_TOP_K = 8
MAX_EVIDENCE_ITEMS = 5
MAX_EXCERPT_CHARS = 2000
MAX_TOOL_RESULT_CHARS = 12000

KNOWLEDGE_TOOL_NAMES = (
    "search_document_evidence",
    "search_graph_evidence",
    "search_entity_neighborhood",
    "search_community_evidence",
    "query_knowledge_graph",
)


@dataclass(frozen=True)
class Neo4jSettings:
    uri: str
    username: str
    password: str
    database: str


def load_neo4j_settings() -> Neo4jSettings:
    names = ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "NEO4J_DATABASE")
    values = {name: os.environ.get(name, "").strip() for name in names}
    missing = [name for name, value in values.items() if not value]
    if missing:
        raise ValueError("Neo4j configuration is missing.")
    return Neo4jSettings(
        uri=values["NEO4J_URI"],
        username=values["NEO4J_USERNAME"],
        password=values["NEO4J_PASSWORD"],
        database=values["NEO4J_DATABASE"],
    )
