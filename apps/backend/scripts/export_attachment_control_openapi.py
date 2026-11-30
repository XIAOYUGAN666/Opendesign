"""Export the attachment intent authority without starting services."""
import json
import sys
from pathlib import Path
from pydantic.json_schema import models_json_schema

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.interfaces.langgraph.routes.attachments import UploadIntent, AttachmentCapabilities
from src.agent.models.types import ModelId
from pydantic import TypeAdapter
from src.agent.attachments.contracts_generated import AttachmentView

_, schema = models_json_schema([(m, "validation") for m in [UploadIntent, AttachmentCapabilities, AttachmentView]], ref_template="#/components/schemas/{model}")
def content(model):
    return {"application/json": {"schema": {"$ref": "#/components/schemas/" + model}}}
document = {
    "openapi": "3.1.0", "info": {"title": "Attachment Control", "version": "1"},
    "components": {"schemas": schema["$defs"]},
    "paths": {
        "/attachments/uploads": {"post": {"requestBody": {"required": True, "content": content("UploadIntent")}, "responses": {"201": {"description": "Registered upload", "content": content("AttachmentView")}}}},
        "/attachments/capabilities": {"get": {"parameters": [{"name": "threadId", "in": "query", "required": True, "schema": {"type": "string", "format": "uuid"}}, {"name": "model", "in": "query", "schema": TypeAdapter(ModelId).json_schema()}], "responses": {"200": {"description": "Capabilities", "content": content("AttachmentCapabilities")}}}},
    },
}
target = ROOT / "schema/attachment-control.openapi.json"
encoded = json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
if "--check" in sys.argv:
    if not target.exists() or target.read_text(encoding="utf-8") != encoded:
        raise SystemExit("Attachment control schema drift")
else:
    target.write_text(encoded, encoding="utf-8")
