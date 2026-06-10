from __future__ import annotations

import os
import queue
import threading
from ipaddress import ip_address
from typing import Any

from app.integrations.dlubal.rfem_mcp_server.settings import RFEMServerSettings

_LOCAL_GRPC_NO_PROXY = "localhost,127.0.0.1,::1"


class RFEMConnectionTimeoutError(TimeoutError):
    """Raised when the RFEM API connection attempt exceeds the local deadline."""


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
        return self.connect()

    def connect(self, *, timeout_seconds: float | None = None):
        if timeout_seconds is None:
            return self._connect_or_raise()

        result_queue: queue.Queue[tuple[str, Any]] = queue.Queue(maxsize=1)

        def run() -> None:
            try:
                result_queue.put(("ok", self._connect_or_raise()))
            except Exception as exc:
                result_queue.put(("error", exc))

        thread = threading.Thread(target=run, name="rfem-api-connect", daemon=True)
        thread.start()
        thread.join(max(timeout_seconds, 0.1))
        if thread.is_alive():
            raise RFEMConnectionTimeoutError(
                f"RFEM API connection did not respond within {timeout_seconds:.1f}s"
            )
        status, payload = result_queue.get()
        if status == "error":
            raise payload
        return payload

    @property
    def is_connected(self) -> bool:
        return self.check_connected()

    def check_connected(self, *, timeout_seconds: float | None = None) -> bool:
        if self._app is None:
            return False
        app = self._app
        try:
            if timeout_seconds is None:
                app.get_application_info()
            else:
                self._call_with_timeout(
                    app.get_application_info,
                    timeout_seconds=timeout_seconds,
                    timeout_message=(
                        f"RFEM API health check did not respond within {timeout_seconds:.1f}s"
                    ),
                )
            return True
        except Exception:
            return False

    def _connect_or_raise(self):
        with self._lock:
            app = self._app

        if app is not None:
            try:
                app.get_application_info()
                return app
            except Exception:
                pass

        app = self._create_application()
        with self._lock:
            self._app = app
        return app

    def _call_with_timeout(self, fn, *, timeout_seconds: float, timeout_message: str):
        result_queue: queue.Queue[tuple[str, Any]] = queue.Queue(maxsize=1)

        def run() -> None:
            try:
                result_queue.put(("ok", fn()))
            except Exception as exc:
                result_queue.put(("error", exc))

        thread = threading.Thread(target=run, name="rfem-api-check", daemon=True)
        thread.start()
        thread.join(max(timeout_seconds, 0.1))
        if thread.is_alive():
            raise RFEMConnectionTimeoutError(timeout_message)
        status, payload = result_queue.get()
        if status == "error":
            raise payload
        return payload

    def _create_application(self):
        application_cls = self._application_class()
        if _is_loopback_host(self.settings.api_url):
            _configure_loopback_grpc()
        return application_cls(
            api_key_name=self.settings.api_key_name,
            api_key_value=self.settings.api_key,
            url=self.settings.api_url,
        )


def _is_loopback_host(host: str) -> bool:
    normalized = str(host or "").strip().lower()
    if normalized == "localhost":
        return True
    try:
        return ip_address(normalized).is_loopback
    except ValueError:
        return False


def _merge_csv_values(existing: str | None, required: str) -> str:
    values: list[str] = []
    for raw in (existing or "", required):
        for item in raw.split(","):
            value = item.strip()
            if value and value not in values:
                values.append(value)
    return ",".join(values)


def _configure_loopback_grpc() -> None:
    for key in (
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "GRPC_PROXY",
        "grpc_proxy",
    ):
        os.environ.pop(key, None)
    os.environ["no_grpc_proxy"] = _merge_csv_values(
        os.environ.get("no_grpc_proxy"),
        _LOCAL_GRPC_NO_PROXY,
    )
    os.environ["no_proxy"] = _merge_csv_values(os.environ.get("no_proxy"), _LOCAL_GRPC_NO_PROXY)
    os.environ["NO_PROXY"] = _merge_csv_values(os.environ.get("NO_PROXY"), _LOCAL_GRPC_NO_PROXY)
    try:
        from dlubal.api.common import connection

        if not any(option[0] == "grpc.enable_http_proxy" for option in connection.options):
            connection.options.append(("grpc.enable_http_proxy", 0))
    except Exception:
        pass
