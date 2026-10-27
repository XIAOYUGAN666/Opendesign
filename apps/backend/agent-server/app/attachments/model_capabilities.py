"""Conservative app limits layered on the official model profile and endpoint."""

from dataclasses import dataclass
from urllib.parse import urlsplit
from langchain_openai import ChatOpenAI
from langchain_core.runnables import RunnableBinding
from app.agent.params.model.deepseek import DeepSeekReasoningChatModel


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
    if isinstance(model, DeepSeekReasoningChatModel):
        endpoint = model.openai_api_base or "https://api.deepseek.com/v1"
        parsed_endpoint = urlsplit(endpoint)
        if (
            parsed_endpoint.hostname != "api.deepseek.com"
            or parsed_endpoint.scheme != "https"
        ):
            return MediaCapabilities()
        if model.model_name == "deepseek-flash":
            return MediaCapabilities(images=True)
        return MediaCapabilities()
    if not isinstance(model, ChatOpenAI):
        return MediaCapabilities()
    parsed_endpoint = urlsplit(model.openai_api_base or "https://api.openai.com/v1")
    if (
        parsed_endpoint.hostname != "api.openai.com"
        or parsed_endpoint.scheme != "https"
    ):
        return MediaCapabilities()
    if model.model_name == "gpt-6-luna":
        return MediaCapabilities(images=True, pdf=True)
    profile = model.profile or {}
    return MediaCapabilities(
        images=profile.get("image_inputs") is True,
        pdf=profile.get("pdf_inputs") is True,
        tool_images=profile.get("image_inputs") is True
        and profile.get("image_tool_message") is True,
        tool_pdf=profile.get("pdf_inputs") is True and profile.get("pdf_tool_message") is True,
    )
