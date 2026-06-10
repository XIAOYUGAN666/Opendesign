from __future__ import annotations

from app.integrations.dlubal.rfem_mcp_server.server import create_app as _legacy_create_app
from app.integrations.dlubal.rfem_mcp_server.settings import RFEMServerSettings


def create_app(
    settings: RFEMServerSettings | None = None,
    *,
    application_cls: type | None = None,
):
    return _legacy_create_app(
        settings=settings or RFEMServerSettings.from_env(),
        application_cls=application_cls,
    )
