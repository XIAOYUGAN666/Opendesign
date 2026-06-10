from __future__ import annotations

import threading
from typing import Any

from app.integrations.dlubal.rfem_mcp_server.settings import RFEMServerSettings


class RFEMSession:
    def __init__(
        self,
        settings: RFEMServerSettings,
        *,
        application_cls: type | None = None,
    ) -> None:
        self.settings = settings
        self.application_cls = application_cls
        self._app: Any | None = None
        self._lock = threading.Lock()

    def _application_class(self):
        if self.application_cls is not None:
            return self.application_cls
        from dlubal.api.rfem.application import Application

        return Application

    def get_active_app(self):
        with self._lock:
            if self._app is None:
                self._app = self._create_application()
                return self._app
            try:
                self._app.get_application_info()
            except Exception:
                self._app = self._create_application()
            return self._app

    @property
    def is_connected(self) -> bool:
        if self._app is None:
            return False
        try:
            self._app.get_application_info()
            return True
        except Exception:
            return False

    def _create_application(self):
        application_cls = self._application_class()
        return application_cls(
            api_key_name=self.settings.api_key_name,
            api_key_value=self.settings.api_key,
        )
