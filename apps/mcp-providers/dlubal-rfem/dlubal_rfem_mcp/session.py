from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from contextlib import contextmanager
from typing import Any, Protocol


logger = logging.getLogger("dlubal_rfem_mcp.worker")


class ApplicationLike(Protocol):
    def get_application_info(self) -> Any: ...


ApplicationFactory = Callable[..., ApplicationLike]


def _default_application_factory(**kwargs: Any) -> ApplicationLike:
    from dlubal.api.rfem.application import Application

    return Application(**kwargs)


class RfemSession:
    def __init__(
        self,
        api_key_name: str,
        api_key_value: str,
        api_url: str = "localhost",
        api_port: int = 9000,
        application_factory: ApplicationFactory | None = None,
    ) -> None:
        self._api_key_name = api_key_name
        self._api_key_value = api_key_value
        self._api_url = api_url
        self._api_port = api_port
        self._application_factory = application_factory or _default_application_factory
        self._lock = threading.Lock()

    @contextmanager
    def connection(
        self,
        timeout: float = 600.0,
        *,
        cleanup_warnings: list[str] | None = None,
    ):
        acquired = self._lock.acquire(timeout=timeout)
        if not acquired:
            raise RuntimeError("RFEM is busy executing another request. Try again later.")
        app: ApplicationLike | None = None
        try:
            for attempt in range(3):
                try:
                    app = self._application_factory(
                        api_key_name=self._api_key_name,
                        api_key_value=self._api_key_value,
                        url=self._api_url,
                        port=self._api_port,
                    )
                    break
                except Exception:
                    if attempt == 2:
                        raise
                    time.sleep(0.5)
            if app is None:
                raise RuntimeError("RFEM connection was not created")
            yield app
        finally:
            try:
                if app is not None and hasattr(app, "close_connection"):
                    app.close_connection()
            except Exception as exc:
                if cleanup_warnings is not None:
                    cleanup_warnings.append("connectionCleanupFailed")
                logger.warning(
                    "RFEM connection cleanup failed",
                    extra={"error_kind": type(exc).__name__},
                )
            finally:
                self._lock.release()

    def is_connected(self) -> bool:
        try:
            with self.connection(timeout=1.0) as app:
                try:
                    app.get_application_info()
                except Exception:
                    return False
                return True
        except Exception:
            return False
