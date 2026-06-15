import json

from app.modules.knowledge.agent.tools import build_knowledge_search_tool


class FakeRetrievalService:
    def search(self, query, *, top_k, vector_weight, similarity_threshold, source_ids=None):
        return {
            "query": query,
            "hits": [
                {
                    "chunk_id": "chunk-1",
                    "content": "OpenDesign 支持混合检索。",
                    "citation": "guide.md",
                    "combined_score": 0.91,
                }
            ],
        }


def test_knowledge_search_tool_returns_structured_json():
    tool = build_knowledge_search_tool(FakeRetrievalService())

    payload = json.loads(tool.invoke({"query": "混合检索", "k": 3}))

    assert payload["status"] == "ready"
    assert payload["query"] == "混合检索"
    assert payload["hits"][0]["citation"] == "guide.md"
    assert payload["answer_policy"]
