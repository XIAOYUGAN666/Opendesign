"""LangGraph http.app entrypoint for the OpenDesign auxiliary API."""

from app.api.app import app
from app.api.deps import SETTINGS

__all__ = ["SETTINGS", "app"]
