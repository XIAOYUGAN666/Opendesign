"""Evaluate ranked source anchors on the three specified, published originals."""

import json
import math
import os
from pathlib import Path
from statistics import mean, median
from time import perf_counter
from types import SimpleNamespace

import pytest
from qdrant_client import models as q

from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.subagents.knowledge_researcher.config import LIMITS
from app.agent.params.subagents.knowledge_researcher.contracts_generated import PublicationSnapshotView
from app.agent.params.subagents.knowledge_researcher.definition import create_luna_research_model
from app.agent.params.subagents.knowledge_researcher.retrieval.engine import open_direct_retrieval
from app.agent.params.subagents.knowledge_researcher.retrieval.filters import libraries
from app.agent.params.subagents.knowledge_researcher.retrieval.models import SearchTarget
from app.agent.params.subagents.knowledge_researcher.tools.decision import select_candidates


CASES = (
    ("ordinary_building_years", "表 2.2.2-1 普通房屋和构筑物 设计工作年限", "GB 55001", (13,)),
    ("snow_condition", "4.5.4 屋面积雪滑落不受阻挡", "GB 55001", (31,)),
    ("seismic_site_table", "表 3.1.2 场地类别 土层等效剪切波速 覆盖层厚度", "GB 55002", (17, 18)),
    ("timber_seismic_chapter", "5.6 木结构 抗震", "GB 55002", (39, 40)),
    ("adhesives", "表 2.12 胶合木允许使用的胶黏剂 使用环境 2 胶黏方向", "胶合木", (18,)),
    ("bearing_figure", "图 3.4 胶合木梁与支座", "胶合木", (41,)),
    ("sampling_cross_reference", "胶合木生产质量控制 抽样检查 表 2.12 表 2.13", "胶合木", (18, 19)),
)
K = 10


def measure(points, document_token, expected_pages):
    relevant = set()
    first = None
    dcg = 0.0
    for rank, point in enumerate(points[:K], 1):
        payload = point.payload
        if document_token.casefold() not in payload["document_name"].casefold():
            continue
        pages = {item.get("physical_page", item.get("physicalPage")) for item in payload.get("source_locations", ())}
        fresh = (pages & set(expected_pages)) - relevant
        if fresh:
            relevant.update(fresh)
            dcg += 1 / math.log2(rank + 1)
            first = first or rank
    ideal = sum(1 / math.log2(i + 2) for i in range(len(expected_pages)))
    return {
        "precision_at_10": len(relevant) / K,
        "recall_at_10": len(relevant) / len(expected_pages),
        "ndcg_at_10": dcg / ideal,
        "first_correct_rank": first,
    }


@pytest.mark.skipif(
    not os.getenv("KNOWLEDGE_ACCEPTANCE_SNAPSHOT"),
    reason="requires an explicitly exported snapshot of the published acceptance corpus",
)
async def test_real_source_rankings():
    snapshot = PublicationSnapshotView.model_validate_json(
        Path(os.environ["KNOWLEDGE_ACCEPTANCE_SNAPSHOT"]).read_bytes()
    )
    target = SearchTarget()
    library, = libraries(snapshot, target)
    scope = library.scope(target)
    fields = ("document_name", "source_locations", "preview")
    outcomes = {}
    timings = {}
    by_case = {}
    validations = {}
    decision = create_luna_research_model(ModelEnvironment(os.environ["OPENAI_API_KEY"], ""))
    decision_runtime = SimpleNamespace(decision_model=decision, tokens=0, limits=LIMITS)

    async def timed(name, request):
        start = perf_counter()
        result = await request
        timings.setdefault(name, []).append((perf_counter() - start) * 1000)
        return result

    async with open_direct_retrieval() as engine:
        client = engine.client
        provider = engine.embeddings
        for case, query, document, pages in CASES:
            vector = await timed("embedding", provider.embed(query, library.index.profile.encoding))
            points = {}
            for strategy in ("lexical", "semantic", "hybrid"):
                points[strategy] = await timed(strategy, engine.ranked(
                    library, target, query, strategy, vector=vector, limit=K, fields=fields,
                ))
            points["dbsf"] = (await timed("dbsf", client.query_points(
                library.index.collection, query=q.FusionQuery(fusion=q.Fusion.DBSF),
                prefetch=[
                    q.Prefetch(query=q.TextQuery(text=query), using="search_text", filter=scope, params=library.idf(), limit=48),
                    q.Prefetch(query=vector, using="dense", filter=scope, limit=48),
                ],
                query_filter=scope, limit=K, with_payload=list(fields), with_vectors=False,
            ))).points
            original = points["hybrid"]
            if original and provider.rerank_model:
                order = await timed("rerank", provider.rerank(query, [point.payload.get("preview", "") for point in original]))
                points["rerank"] = [original[index] for index in order]
            if original:
                result = await timed("decision", select_candidates([{
                    "query": query, "hits": [{"index": i, "excerpt": point.payload.get("preview", "")}
                    for i, point in enumerate(original)],
                }], decision_runtime))
                points["decision"] = [original[hit["index"]] for hit in result[0]["hits"]]
            by_case[case] = {}
            for strategy, ranking in points.items():
                metrics = measure(ranking, document, pages)
                by_case[case][strategy] = metrics["first_correct_rank"]
                outcomes.setdefault(strategy, []).append(metrics)
            validations[case] = by_case[case]["hybrid"] is not None
    report = {
        "ranks": by_case,
        "average": {
            strategy: {
                metric: round(mean(row[metric] for row in values), 3)
                for metric in ("precision_at_10", "recall_at_10", "ndcg_at_10")
            }
            for strategy, values in outcomes.items()
        },
        "milliseconds": {
            strategy: [round(median(values), 1), round(sorted(values)[math.ceil(len(values) * 0.95) - 1], 1)]
            for strategy, values in timings.items()
        },
        "decision_tokens": decision_runtime.tokens,
    }
    print(json.dumps(report, ensure_ascii=False))
    assert all(validations.values()), validations
