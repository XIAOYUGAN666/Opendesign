"""Persistent RFEM gRPC session with auto-reconnect."""

import logging
import threading
import time
from contextlib import contextmanager

logger = logging.getLogger("dlubal_rfem_mcp.rfem")


class RFEMSession:
    """
    Per-call RFEM connection with a serialising lock.
    Each rfem_run_script() call opens a fresh connection and closes it on exit.
    """

    def __init__(
        self,
        api_key_value: str,
        url: str,
        port: int,
        *,
        expected_build: str | None = None,
    ):
        self._lock = threading.Lock()
        if not api_key_value:
            raise ValueError("credentialMissing")
        self._api_key_value = api_key_value
        self._url = url
        self._port = port
        self._expected_build = expected_build

    @contextmanager
    def connection(self, timeout: float = 0.0):
        acquired = self._lock.acquire(timeout=timeout)
        if not acquired:
            raise RuntimeError(
                "RFEM is busy executing another request. Try again when it finishes."
            )
        app = None
        try:
            for attempt in range(3):
                try:
                    from dlubal.api.rfem.application import Application

                    app = Application(
                        api_key_value=self._api_key_value,
                        url=self._url,
                        port=self._port,
                    )
                    break
                except Exception:
                    if attempt == 2:
                        raise
                    time.sleep(0.5)
            if app is None:
                raise RuntimeError("rfemUnavailable")
            if self._expected_build is not None:
                # Dlubal exposes the public product version separately from the
                # exact build.  For example, version is ``6.14.0013`` while
                # full_version starts with ``6.14.0013.249.`` and then carries
                # the source revision.  Host compatibility is pinned to those
                # first four full-version components.
                full_version = str(
                    getattr(app.get_application_info(), "full_version", "") or ""
                )
                if not (
                    full_version == self._expected_build
                    or full_version.startswith(self._expected_build + ".")
                ):
                    raise ValueError("unsupportedSoftwareVersion")
            yield app
        finally:
            try:
                if app is not None:
                    app.close_connection()
            except Exception as exc:
                from dlubal_rfem_mcp.rfem.execution import ExecutionUncertain

                raise ExecutionUncertain(
                    "RFEM connection cleanup failed; execution outcome requires inspection."
                ) from exc
            finally:
                self._lock.release()
