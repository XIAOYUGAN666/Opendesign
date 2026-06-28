from __future__ import annotations

import threading
from collections.abc import Callable
from typing import Any, Protocol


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
        application_factory: ApplicationFactory | None = None,
    ) -> None:
        self._api_key_name = api_key_name
        self._api_key_value = api_key_value
        self._api_url = api_url
        self._application_factory = application_factory or _default_application_factory
        self._app: ApplicationLike | None = None
        self._lock = threading.RLock()

    def get_active_app(self) -> ApplicationLike:
        with self._lock:
            if self._app is not None:
                try:
                    self._app.get_application_info()
                    return self._app
                except Exception:
                    self._app = None

            self._app = self._application_factory(
                api_key_name=self._api_key_name,
                api_key_value=self._api_key_value,
                url=self._api_url,
            )
            return self._app

    @property
    def is_connected(self) -> bool:
        with self._lock:
            if self._app is None:
                return False
            try:
                self._app.get_application_info()
            except Exception:
                return False
            return True

