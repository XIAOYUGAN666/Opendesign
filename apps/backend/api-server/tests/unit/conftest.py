"""Unit tests isolate database-backed background workers; integration tests use PostgreSQL."""

from unittest.mock import AsyncMock

import pytest

from src.modules.attachments.extraction import ExtractionService


@pytest.fixture(autouse=True)
def isolated_attachment_lifespan(monkeypatch):
    monkeypatch.setattr(ExtractionService, "start", AsyncMock())
    monkeypatch.setattr(ExtractionService, "stop", AsyncMock())
