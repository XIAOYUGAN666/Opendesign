"""LangChain tools exposed to the isolated knowledge investigation."""

from __future__ import annotations

import json
from time import perf_counter
from typing import Annotated

from langchain.tools import ToolRuntime
from langchain_core.tools import InjectedToolArg, StructuredTool
from pydantic import ConfigDict, Field, SkipValidation, create_model

from app.agent.params.subagents.knowledge_researcher.retrieval.artifact_tools import artifact_tools
from app.agent.params.subagents.knowledge_researcher.retrieval.artifacts import ArtifactRetrieval
from app.agent.params.subagents.knowledge_researcher.retrieval.engine import DirectRetrieval
from app.agent.params.subagents.knowledge_researcher.retrieval.tools import direct_tools
from app.agent.params.subagents.knowledge_researcher.schemas import Identifier
from app.agent.params.subagents.knowledge_researcher.state import ResearchRun
from app.agent.params.subagents.knowledge_researcher.tools.analysis import analyze_evidence
from app.agent.params.subagents.knowledge_researcher.tools.decision import select_candidates
from app.agent.params.subagents.knowledge_researcher.tools.plan import update_research_plan
from app.agent.params.subagents.knowledge_researcher.tools.recall import recall_verified_items

_TEXT_SEARCH = frozenset({"search_hybrid", "search_lexical", "search_semantic"})
_PRODUCTS = {
    "navigate_tree": {"navigation", "tree"},
    "list_document_outline": {"page_index"},
    "navigate_structure": {"page_index"},
    "graph_explore": {"graph"},
    "graph_doc_outline": {"graph"},
    "navigate_mindmap": {"mindmap"},
    "search_timeline": {"timeline"},
    "wiki_query": {"wiki"},
    "search_compiled_claims": {"claims"},
}


def _evidence_ids(value):
    if isinstance(value, dict):
        if isinstance(value.get("evidence_id"), str):
            yield value["evidence_id"]
        for item in value.values():
            yield from _evidence_ids(item)
    elif isinstance(value, (tuple, list)):
        for item in value:
            yield from _evidence_ids(item)


def _track(tool: StructuredTool) -> StructuredTool:
    schema = create_model(
        tool.name + "_input", __base__=tool.args_schema,
        __config__=ConfigDict(arbitrary_types_allowed=True),
        item_id=(Identifier | None, None), runtime=(Annotated[ToolRuntime, SkipValidation(), InjectedToolArg()], Field(exclude=True)),
    )

    async def invoke(runtime: ToolRuntime[ResearchRun], item_id: str | None = None, **kwargs):
        run = runtime.context
        plan = {item.item_id: item for item in run.plan(runtime.state)}
        if item_id is None and len(plan) == 1:
            item_id = next(iter(plan))
        rejection = None
        if (item_id is None and len(plan) > 1) or (plan and item_id is not None and item_id not in plan):
            rejection = {"status": "select_research_item", "items": list(plan)}
        if item_id in plan:
            missing = set(plan[item_id].depends_on) - set(run.supporting_items.values())
            if missing:
                rejection = {"status": "waiting_for_evidence", "items": sorted(missing)}
        if rejection:
            return (json.dumps(rejection), {}) if tool.response_format == "content_and_artifact" else rejection
        with run.measure(tool.name):
            result = await tool.coroutine(**kwargs)
        if tool.name in _TEXT_SEARCH:
            result = await select_candidates(result, run, measure=lambda: run.measure("decision"))
        if run.first_candidate_ms is None and (
            (tool.name in _TEXT_SEARCH and any(group["hits"] for group in result))
            or (tool.name == "locate_evidence" and result["hits"])
        ):
            run.first_candidate_ms = round((perf_counter() - run.started_at) * 1000)
        key = item_id or "task"
        run.observed_tools.setdefault(key, set()).add(tool.name)
        if tool.response_format == "content_and_artifact":
            payload = json.loads(result[0])
        else:
            payload = result
        for identifier in _evidence_ids(payload):
            if identifier in run.evidence.records:
                run.supporting_items.setdefault(identifier, key)
        return result

    return StructuredTool.from_function(
        name=tool.name, description=tool.description, coroutine=invoke,
        args_schema=schema, response_format=tool.response_format, handle_tool_error=True,
    )


async def research_tools(engine: DirectRetrieval, run: ResearchRun) -> tuple:
    snapshot = await run.snapshot()
    available = {artifact.kind for artifact in snapshot.artifacts} | {
        kind for member in snapshot.members for kind in member.artifact_kinds
    }
    native = direct_tools(engine, run.snapshot, run.authority, run.correlation)
    compiled = artifact_tools(ArtifactRetrieval(engine, run.evidence))
    return (
        *(_track(tool) for tool in (*native, *compiled) if tool.name not in _PRODUCTS or _PRODUCTS[tool.name] & available),
        update_research_plan, analyze_evidence, recall_verified_items,
    )
