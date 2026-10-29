"""Media inputs explicitly supported by the configured model and endpoint."""

from dataclasses import dataclass
from urllib.parse import urlsplit

from langchain_core.runnables import RunnableBinding
from langchain_openai import ChatOpenAI


@dataclass(frozen=True)
class MediaCapabilities:
    images: bool = False
    pdf: bool = False
    tool_images: bool = False
    tool_pdf: bool = False


def _deepseek_endpoint(model: ChatOpenAI) -> bool:
    endpoint = urlsplit(model.openai_api_base or "")
    return endpoint.scheme == "https" and endpoint.hostname == "api.deepseek.com"


def _openai_endpoint(model: ChatOpenAI) -> bool:
    endpoint = urlsplit(model.openai_api_base or "https://api.openai.com/v1")
    return endpoint.scheme == "https" and endpoint.hostname == "api.openai.com"


def model_capabilities(model) -> MediaCapabilities:
    while isinstance(model, RunnableBinding):
        model = model.bound
    if not isinstance(model, ChatOpenAI):
        return MediaCapabilities()

    if _deepseek_endpoint(model):
        if model.model_name == "deepseek-flash":
            return MediaCapabilities(images=True, tool_images=True)
        return MediaCapabilities()

    if not _openai_endpoint(model):
        return MediaCapabilities()
    if model.model_name == "gpt-6-luna":
        return MediaCapabilities(images=True, pdf=True, tool_images=True)

    profile = model.profile or {}
    return MediaCapabilities(
        images=profile.get("image_inputs") is True,
        pdf=profile.get("pdf_inputs") is True,
        tool_images=profile.get("image_inputs") is True
        and profile.get("image_tool_message") is True,
        tool_pdf=profile.get("pdf_inputs") is True
        and profile.get("pdf_tool_message") is True,
    )
