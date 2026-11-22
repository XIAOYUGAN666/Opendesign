"""Versioned compilation products for the knowledge ingestion pipeline."""

from typing import Literal

CompilationKind = Literal["page_index", "tree", "graph", "mindmap", "timeline", "wiki", "claims"]
