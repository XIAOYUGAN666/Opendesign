"""Shared Plugin HTTP authentication and decoding."""

import httpx
from pydantic import TypeAdapter, ValidationError
from starlette.requests import Request
from starlette.responses import JSONResponse

from src.agent.plugins.package.trust import read_json
from src.interfaces.langgraph.route_auth import has_control_access, has_expected_control_host, has_plugin_role


async def _body(request, model):
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > 65536:
            raise ValueError("invalidRequest")
    return TypeAdapter(model).validate_python(read_json(bytes(data)))


def _runtime(request):
    return request.app.state.local_plugin_runtime


def authorize(request: Request, role: str) -> JSONResponse | None:
    if (not has_expected_control_host(request) or request.url.query
            or len(request.headers.getlist("host")) != 1 or len(request.headers.getlist("authorization")) != 1):
        return JSONResponse({"error": {"category": "invalidRequest"}}, 400)
    if not (has_control_access(request) if role == "control" else has_plugin_role(request, role)):
        return JSONResponse({"error": {"category": "forbidden"}}, 403)
    return None


def _authorized(endpoint, role="ui"):
    async def dispatch(request: Request):
        if (denied := authorize(request, role)) is not None:
            return denied
        try:
            result = await endpoint(request)
        except ValidationError:
            return JSONResponse({"error": {"category": "invalidRequest"}}, 400)
        except FileNotFoundError:
            return JSONResponse({"error": {"category": "notFound"}}, 404)
        except (ValueError, OSError, httpx.HTTPError) as error:
            category = str(error) if str(error).isascii() and str(error).isalnum() else "pluginManagementFailed"
            return JSONResponse({"error": {"category": category}}, 409)
        if result is None:
            return JSONResponse({"error": {"category": "notFound"}}, 404)
        return JSONResponse(result)

    return dispatch
