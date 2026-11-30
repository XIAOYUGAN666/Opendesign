from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.agent.attachments.media_results import MediaDeliveryArtifactV1


schema = MediaDeliveryArtifactV1.model_json_schema()
schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
schema["$id"] = "media-delivery-artifact-v1"
print(json.dumps(schema, ensure_ascii=False, separators=(",", ":")))
