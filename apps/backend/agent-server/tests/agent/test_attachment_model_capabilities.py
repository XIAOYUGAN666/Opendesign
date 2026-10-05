from langchain_openai import ChatOpenAI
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
