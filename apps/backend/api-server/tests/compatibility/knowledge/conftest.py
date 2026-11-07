from __future__ import annotations

import os
import warnings
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import pytest


@contextmanager
def safe_probe(name: str) -> Iterator[None]:
    """Suppress vendor exception chains and warnings at the probe boundary."""
    __tracebackhide__ = True
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            yield
    except Exception as error:  # noqa: BLE001 -- third-party messages may contain private data.
        # contextlib is also handling the original exception; explicitly suppress it.
        raise pytest.fail.Exception(
            f"{name} contract failed ({type(error).__name__}); inspect privately before enabling ingestion",
            pytrace=False,
        ) from None


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if item.get_closest_marker("provider_live") or item.get_closest_marker("qdrant_live"):
        # Includes output written to OS descriptors or vendor-installed log handlers.
        report.sections.clear()


@pytest.fixture
def require_secret() -> Callable[[str], str]:
    def require(name: str) -> str:
        __tracebackhide__ = True
        value = os.environ.get(name, "").strip()
        if not value:
            pytest.fail(f"live probe requires {name} in the process environment", pytrace=False)
        return value

    return require


@pytest.fixture
def mineru_client(require_secret: Callable[[str], str]) -> Iterator[Any]:
    __tracebackhide__ = True
    token = require_secret("MINERU_TOKEN")
    with safe_probe("MinerU client"):
        from tests.compatibility.knowledge.precision_probe import PrecisionProbe

        client = PrecisionProbe(token)
        try:
            yield client
        finally:
            client.close()
