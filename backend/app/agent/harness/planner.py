from __future__ import annotations

from collections.abc import Iterable, Sequence
from heapq import heappop, heappush
from typing import TypeAlias

from app.agent.harness.middleware import AgentMiddleware

Graph: TypeAlias = dict[str, set[str]]


class MiddlewarePlanError(ValueError):
    pass


def plan_middlewares(
    middlewares: Sequence[AgentMiddleware],
) -> list[AgentMiddleware]:
    middleware_list = list(middlewares)
    name_to_middleware = _middleware_by_name(middleware_list)
    capability_providers = _capability_providers(middleware_list)
    graph = _empty_graph(name_to_middleware)
    indegree = dict.fromkeys(name_to_middleware, 0)

    for middleware in middleware_list:
        _add_capability_edges(
            graph,
            indegree,
            middleware=middleware,
            capability_providers=capability_providers,
        )
        _add_ordering_edges(
            graph,
            indegree,
            middleware=middleware,
            known_names=name_to_middleware.keys(),
        )

    return _topological_sort(
        middleware_list,
        graph=graph,
        indegree=indegree,
        name_to_middleware=name_to_middleware,
    )


def _middleware_by_name(
    middlewares: list[AgentMiddleware],
) -> dict[str, AgentMiddleware]:
    name_to_middleware: dict[str, AgentMiddleware] = {}
    for middleware in middlewares:
        name = middleware.name
        if name in name_to_middleware:
            raise MiddlewarePlanError(f"duplicate middleware name: {name}")
        name_to_middleware[name] = middleware
    return name_to_middleware


def _capability_providers(
    middlewares: list[AgentMiddleware],
) -> dict[str, str]:
    providers: dict[str, str] = {}
    for middleware in middlewares:
        for capability in sorted(middleware.spec["provides"]):
            if capability in providers:
                raise MiddlewarePlanError(
                    "duplicate provided capability "
                    f"{capability!r} from {providers[capability]!r} "
                    f"and {middleware.name!r}"
                )
            providers[capability] = middleware.name
    return providers


def _empty_graph(
    name_to_middleware: dict[str, AgentMiddleware],
) -> Graph:
    return {name: set() for name in name_to_middleware}


def _add_capability_edges(
    graph: Graph,
    indegree: dict[str, int],
    *,
    middleware: AgentMiddleware,
    capability_providers: dict[str, str],
) -> None:
    for capability in sorted(middleware.spec["requires"]):
        provider = capability_providers.get(capability)
        if provider is None:
            raise MiddlewarePlanError(
                f"middleware {middleware.name!r} missing capability {capability!r}"
            )
        _add_edge(graph, indegree, provider, middleware.name)

    for capability in sorted(middleware.spec["optional_requires"]):
        provider = capability_providers.get(capability)
        if provider is not None:
            _add_edge(graph, indegree, provider, middleware.name)


def _add_ordering_edges(
    graph: Graph,
    indegree: dict[str, int],
    *,
    middleware: AgentMiddleware,
    known_names: Iterable[str],
) -> None:
    known_name_set = set(known_names)
    for target in sorted(middleware.spec["before"]):
        if target in known_name_set:
            _add_edge(graph, indegree, middleware.name, target)

    for target in sorted(middleware.spec["after"]):
        if target in known_name_set:
            _add_edge(graph, indegree, target, middleware.name)


def _add_edge(
    graph: Graph,
    indegree: dict[str, int],
    source: str,
    target: str,
) -> None:
    if source == target:
        raise MiddlewarePlanError(f"middleware dependency cycle involving: {source}")
    if target in graph[source]:
        return
    graph[source].add(target)
    indegree[target] += 1


def _topological_sort(
    middlewares: list[AgentMiddleware],
    *,
    graph: Graph,
    indegree: dict[str, int],
    name_to_middleware: dict[str, AgentMiddleware],
) -> list[AgentMiddleware]:
    original_index = {
        middleware.name: index for index, middleware in enumerate(middlewares)
    }
    ready: list[tuple[int, str]] = []
    for name, count in indegree.items():
        if count == 0:
            heappush(ready, (original_index[name], name))

    planned: list[AgentMiddleware] = []
    while ready:
        _, name = heappop(ready)
        planned.append(name_to_middleware[name])
        for target in sorted(graph[name], key=original_index.__getitem__):
            indegree[target] -= 1
            if indegree[target] == 0:
                heappush(ready, (original_index[target], target))

    if len(planned) != len(middlewares):
        cycle_names = [
            middleware.name
            for middleware in middlewares
            if indegree[middleware.name] > 0
        ]
        raise MiddlewarePlanError(
            "middleware dependency cycle involving: " + ", ".join(cycle_names)
        )

    return planned
