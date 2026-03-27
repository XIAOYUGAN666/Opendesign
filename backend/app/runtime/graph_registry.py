from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from app.graphs.templates.design_template import build_design_graph
from app.graphs.templates.qa_template import build_qa_graph
from app.state.checkpointer import get_checkpointer

GraphBuilder = Callable[[], object]


@dataclass(slots=True)
class GraphRegistry:
    _builders: dict[str, GraphBuilder] = field(default_factory=dict)
    _compiled: dict[str, object] = field(default_factory=dict)

    def register(self, graph_id: str, builder: GraphBuilder) -> None:
        self._builders[graph_id] = builder

    def list_graphs(self) -> list[str]:
        return sorted(self._builders.keys())

    def get_graph(self, graph_id: str):
        if graph_id not in self._builders:
            raise KeyError(f"未知图模板: {graph_id}")
        if graph_id not in self._compiled:
            builder = self._builders[graph_id]()
            self._compiled[graph_id] = builder.compile(checkpointer=get_checkpointer())
        return self._compiled[graph_id]


REGISTRY = GraphRegistry()
REGISTRY.register("design", build_design_graph)
REGISTRY.register("qa", build_qa_graph)
