from __future__ import annotations

from typing import Any

from app.tools.gateway import TOOL_GATEWAY


class MCPRemoteAdapter:
    async def web_research(
        self,
        *,
        query: str,
        trace_id: str,
        run_id: str,
        mcp_servers: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        if "web_research" not in mcp_servers:
            return {
                "tool_name": "web_research",
                "tool_source": "mock",
                "items": [
                    {
                        "title": "Mock Research Result",
                        "source_ref": "mock://web_research/default",
                        "snippet": f"Mock research summary for: {query}",
                    }
                ],
                "raw": {"mock": True, "query": query},
            }

        result = await TOOL_GATEWAY.execute_unified(
            server="web_research",
            tool="search",
            args={"query": query},
            mcp_servers=mcp_servers,
            trace_id=trace_id,
            run_id=run_id,
        )
        raw_data = result.get("data")
        items = self._normalize_items(raw_data=raw_data, query=query)
        return {
            "tool_name": "web_research",
            "tool_source": str(result.get("tool_source", "mcp_remote")),
            "items": items,
            "raw": raw_data,
        }

    def _normalize_items(self, *, raw_data: Any, query: str) -> list[dict[str, str]]:
        normalized: list[dict[str, str]] = []

        if isinstance(raw_data, dict):
            candidates = raw_data.get("items")
            if isinstance(candidates, list):
                for index, item in enumerate(candidates):
                    if not isinstance(item, dict):
                        continue
                    source_ref = str(item.get("source_ref") or item.get("url") or f"result://{index}")
                    title = str(item.get("title") or f"result-{index + 1}")
                    snippet = str(item.get("snippet") or item.get("summary") or "")
                    normalized.append({"title": title, "source_ref": source_ref, "snippet": snippet})

        if not normalized and isinstance(raw_data, list):
            for index, item in enumerate(raw_data):
                source_ref = f"result://{index}"
                title = f"result-{index + 1}"
                snippet = str(item)
                normalized.append({"title": title, "source_ref": source_ref, "snippet": snippet})

        if not normalized:
            snippet = str(raw_data) if raw_data is not None else f"No remote data for query: {query}"
            normalized.append(
                {
                    "title": "web-research-fallback",
                    "source_ref": "result://fallback",
                    "snippet": snippet,
                }
            )

        return normalized


WEB_RESEARCH_ADAPTER = MCPRemoteAdapter()
