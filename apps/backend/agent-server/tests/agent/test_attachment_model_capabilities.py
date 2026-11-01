from langchain_openai import ChatOpenAI
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.model.factory import create_model
from app.attachments.model_capabilities import model_capabilities


def test_unknown_profile_and_noncanonical_endpoint_fail_closed():
    unknown = ChatOpenAI(model="fixture-unknown", api_key="fixture", profile={})
    assert not model_capabilities(unknown).images
    remote = ChatOpenAI(
        model="fixture",
        api_key="fixture",
        base_url="https://example.com/v1",
        profile={"image_inputs": True, "pdf_inputs": True},
    )
    assert not model_capabilities(remote).images
    known = ChatOpenAI(
        model="fixture",
        api_key="fixture",
        profile={"image_inputs": True, "pdf_inputs": True, "image_tool_message": False},
    )
    result = model_capabilities(known.bind(temperature=0.2))
    assert result.images and result.pdf and not result.tool_images


def test_current_models_expose_their_official_media_inputs():
    environment = ModelEnvironment(openai_api_key="fixture", deepseek_api_key="fixture")

    luna = model_capabilities(create_model("openai:gpt-6-luna", environment))
    assert luna.images and luna.pdf and luna.tool_images

    terra = model_capabilities(create_model("openai:gpt-6.1-terra", environment))
    assert terra.images and terra.pdf and terra.tool_images
    assert not terra.tool_pdf

    flash = model_capabilities(create_model("deepseek:deepseek-flash", environment))
    assert flash.images and flash.tool_images and not flash.pdf
