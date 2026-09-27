"""Conservative app limits layered on the official model profile and endpoint."""

from dataclasses import dataclass
from urllib.parse import urlsplit
from langchain_openai import ChatOpenAI
from langchain_core.runnables import RunnableBinding


@dataclass(frozen=True)
class MediaCapabilities:
    images: bool = False
    pdf: bool = False
    tool_images: bool = False
    tool_pdf: bool = False
    # Application budget below the provider's documented 50 MB request limit.
    encoded_budget: int = 10 * 1024 * 1024


def model_capabilities(model) -> MediaCapabilities:
    while isinstance(model, RunnableBinding):
        model = model.bound
    if not isinstance(model, ChatOpenAI):
        return MediaCapabilities()
    endpoint = model.openai_api_base or "https://api.openai.com/v1"
    if urlsplit(endpoint).hostname != "api.openai.com" or urlsplit(endpoint).scheme != "https":
        return MediaCapabilities()
    profile = model.profile or {}
    return MediaCapabilities(
        images=profile.get("image_inputs") is True,
        pdf=profile.get("pdf_inputs") is True,
        tool_images=profile.get("image_inputs") is True
        and profile.get("image_tool_message") is True,
        tool_pdf=profile.get("pdf_inputs") is True and profile.get("pdf_tool_message") is True,
    )
