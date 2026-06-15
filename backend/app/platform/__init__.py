"""Shared infrastructure for the OpenDesign backend."""

from app.platform.config import SETTINGS, AppSettings
from app.platform.context import RequestContext

__all__ = ["SETTINGS", "AppSettings", "RequestContext"]
