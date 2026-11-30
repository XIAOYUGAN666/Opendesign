"""Generate the Desktop knowledge search contract from the Agent Server models."""

import json
import sys
from pathlib import Path

from pydantic.json_schema import models_json_schema

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.interfaces.langgraph.routes.knowledge_search import KnowledgeSearchRequest, KnowledgeSearchResponse, routes

_, schema = models_json_schema(
    [(model, "validation") for model in (KnowledgeSearchRequest, KnowledgeSearchResponse)],
    ref_template="#/components/schemas/{model}",
)


def body(model):
    return {"application/json": {"schema": {"$ref": f"#/components/schemas/{model.__name__}"}}}


document = {
    "openapi": "3.1.0",
    "info": {"title": "Knowledge Search", "version": "1"},
    "components": {"schemas": schema["$defs"]},
    "paths": {
        route.path: {
            "post": {
                "requestBody": {"required": True, "content": body(KnowledgeSearchRequest)},
                "responses": {
                    "200": {"description": "Search result", "content": body(KnowledgeSearchResponse)},
                },
            },
        }
        for route in routes
    },
}
target = ROOT / "schema/knowledge-search.openapi.json"
encoded = json.dumps(document, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
if "--check" in sys.argv:
    if not target.exists() or target.read_text(encoding="utf-8") != encoded:
        raise SystemExit("Knowledge search schema drift")
else:
    target.write_text(encoded, encoding="utf-8")
