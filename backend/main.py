"""LangGraph http.app entrypoint for the OpenDesign auxiliary API."""

from app.api.app import app
from app.platform.config import SETTINGS

__all__ = ["SETTINGS", "app"]
