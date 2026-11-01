from __future__ import annotations

import base64

from langchain_openai import ChatOpenAI

from app.attachments.media_limits import (
    DEEPSEEK_RESPONSES_LIMITS_URL,
    OPENAI_IMAGE_LIMITS_URL,
    MediaLimits,
    check_media_limits,
    media_limits,
)
from app.agent.params.model.environment import ModelEnvironment
from app.agent.params.model.factory import create_model


def _png(width: int = 1, height: int = 1, *, trailer: bytes = b"") -> bytes:
    return (
        b"\x89PNG\r\n\x1a\n"
        + b"\x00\x00\x00\rIHDR"
        + width.to_bytes(4, "big")
        + height.to_bytes(4, "big")
        + b"\x08\x06\x00\x00\x00"
        + trailer
    )


def _block(data: bytes, mime_type: str = "image/png") -> dict[str, str]:
    return {
        "type": "image",
        "data": base64.b64encode(data).decode("ascii"),
        "mimeType": mime_type,
    }


def test_current_model_limits_are_provider_and_model_specific() -> None:
    environment = ModelEnvironment(openai_api_key="fixture", deepseek_api_key="fixture")

    flash_limits = media_limits(create_model("deepseek:deepseek-flash", environment))
    assert flash_limits.source_url == DEEPSEEK_RESPONSES_LIMITS_URL
    assert flash_limits.max_inline_image_bytes == 32 * 1024 * 1024
    assert flash_limits.max_total_image_bytes == 64 * 1024 * 1024
    assert flash_limits.max_images == 600
    assert flash_limits.max_image_dimension_px == 8192
    assert flash_limits.dimension_threshold_count == 15
    assert flash_limits.dimension_threshold_px == 4096
    assert flash_limits.max_request_body_bytes == 48 * 1024 * 1024

    luna_limits = media_limits(create_model("openai:gpt-6-luna", environment))
    assert luna_limits.source_url == OPENAI_IMAGE_LIMITS_URL
    assert luna_limits.max_images == 1500
    assert luna_limits.max_request_body_bytes == 512 * 1024 * 1024
    assert luna_limits.max_inline_image_bytes is None
    assert luna_limits.max_image_dimension_px is None

    terra_limits = media_limits(create_model("openai:gpt-6.1-terra", environment))
    assert terra_limits == luna_limits


def test_unknown_official_limits_do_not_create_an_application_cap() -> None:
    unknown = ChatOpenAI(
        model="deepseek-v4-pro",
        api_key="fixture",
        base_url="https://api.deepseek.com",
        use_responses_api=True,
    )
    limits = media_limits(unknown)
    assert limits.max_images is None
    assert limits.max_inline_image_bytes is None
    assert limits.max_total_image_bytes is None
    assert limits.max_image_dimension_px is None
    assert check_media_limits([_block(_png())], limits=limits) == ()


def test_image_above_old_ten_mib_cutoff_is_not_rejected() -> None:
    environment = ModelEnvironment(openai_api_key="fixture", deepseek_api_key="fixture")
    limits = media_limits(create_model("deepseek:deepseek-flash", environment))
    image = _png(trailer=b"x" * (10 * 1024 * 1024))

    assert check_media_limits([_block(image)], limits=limits) == ()


def test_deepseek_documented_per_image_and_dimensions_are_enforced() -> None:
    environment = ModelEnvironment(openai_api_key="fixture", deepseek_api_key="fixture")
    limits = media_limits(create_model("deepseek:deepseek-flash", environment))

    too_large = _block(_png(trailer=b"x" * (32 * 1024 * 1024)))
    too_wide = _block(_png(width=8193))
    violations = check_media_limits([too_large, too_wide], limits=limits)

    assert [(item.code, item.media_index) for item in violations] == [
        ("provider_limit", 0),
        ("provider_limit", 1),
    ]


def test_injected_limit_boundaries_separate_single_image_and_total_bytes() -> None:
    limits = MediaLimits(
        supported_formats=("png",),
        max_inline_image_bytes=40,
        max_total_image_bytes=70,
        max_image_dimension_px=10,
    )
    exact = _png(trailer=b"x" * (40 - len(_png())))
    assert check_media_limits([_block(exact)], limits=limits) == ()

    too_large = _block(_png(trailer=b"x" * (41 - len(_png()))))
    assert [
        (item.code, item.media_index)
        for item in check_media_limits([too_large], limits=limits)
    ] == [("provider_limit", 0)]

    per_image_ok = _block(_png(trailer=b"x" * (40 - len(_png()))))
    total_over = check_media_limits([per_image_ok, per_image_ok], limits=limits)
    assert [(item.code, item.media_index) for item in total_over] == [
        ("provider_limit", 1)
    ]


def test_deepseek_conditional_dimensions_and_image_count_are_enforced() -> None:
    environment = ModelEnvironment(openai_api_key="fixture", deepseek_api_key="fixture")
    limits = media_limits(create_model("deepseek:deepseek-flash", environment))
    images = [_block(_png(width=5000)) for _ in range(15)]

    violations = check_media_limits(images, limits=limits)

    assert len(violations) == 15
    assert {item.code for item in violations} == {"provider_limit"}
    assert {item.media_index for item in violations} == set(range(15))
    count_violation = check_media_limits(
        [_block(_png()) for _ in range(601)], limits=limits
    )
    assert count_violation[-1].media_index == 600


def test_invalid_and_unsupported_image_payloads_return_specific_violations() -> None:
    environment = ModelEnvironment(openai_api_key="fixture", deepseek_api_key="fixture")
    limits = media_limits(create_model("deepseek:deepseek-flash", environment))

    violations = check_media_limits(
        [
            {"type": "image", "data": "not-base64", "mimeType": "image/png"},
            _block(b"BM" + b"\x00" * 20, "image/bmp"),
            _block(_png(), "image/jpeg"),
        ],
        limits=limits,
    )

    assert [(item.code, item.media_index) for item in violations] == [
        ("invalid_media", 0),
        ("unsupported_media", 1),
        ("invalid_media", 2),
    ]
