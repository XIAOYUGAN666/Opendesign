"""Export real attachment routes without starting services or reading runtime secrets."""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from fastapi import FastAPI
from fastapi.routing import APIRoute
from src.modules.attachments import internal_routes, routes
from src.modules.common.schemas import ApiErrorEnvelope


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    for name, router, prefix in [
        ("public", routes.router, "/api/v1"),
        ("internal", internal_routes.router, "/api/internal/v1"),
    ]:
        exported = copy.deepcopy(router)
        exported.include_in_schema = True
        for route in exported.routes:
            if isinstance(route, APIRoute):
                route.include_in_schema = True
        app = FastAPI(title=f"Attachments {name}", version="1.0.0")
        app.include_router(exported, prefix=prefix, responses={
            status: {"model": ApiErrorEnvelope} for status in [400, 401, 403, 404, 409, 413, 422, 500, 503]
        })
        content = json.dumps(app.openapi(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        target = ROOT / "schema" / f"attachments-{name}.openapi.json"
        if args.check:
            if not target.exists() or target.read_text(encoding="utf-8") != content:
                print(f"Attachment schema drift: {target.name}", file=sys.stderr)
                return 1
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
