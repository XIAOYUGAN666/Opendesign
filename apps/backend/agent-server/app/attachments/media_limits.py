"""Provider-published image limits for the model and transport in use."""

from __future__ import annotations

import base64
import binascii
import re
import struct
from dataclasses import dataclass
from urllib.parse import urlsplit
from typing import Any

from langchain_core.runnables import RunnableBinding
from langchain_openai import ChatOpenAI
from app.agent.params.model.deepseek_responses import DeepSeekResponses

DEEPSEEK_RESPONSES_LIMITS_URL = "https://api-docs.deepseek.com/guides/responses_api/"
DEEPSEEK_VISION_LIMITS_URL = "https://api-docs.deepseek.com/guides/vision/"
OPENAI_IMAGE_LIMITS_URL = "https://developers.openai.com/api/docs/guides/images-vision"
LIMITS_CHECKED_ON = "2026-10-29"


@dataclass(frozen=True)
class MediaLimits:
    source_url: str | None = None
    checked_on: str | None = None
    supported_formats: tuple[str, ...] | None = None
    max_images: int | None = None
    max_inline_image_bytes: int | None = None
    max_total_image_bytes: int | None = None
    max_image_dimension_px: int | None = None
    dimension_threshold_count: int | None = None
    dimension_threshold_px: int | None = None
    max_request_body_bytes: int | None = None


@dataclass(frozen=True)
class MediaLimitViolation:
    code: str
    media_index: int
    safe_message: str


@dataclass(frozen=True)
class ImagePayload:
    media_index: int
    data: bytes | None
    mime_type: str | None
    url: str | None
    valid: bool


_FORMAT_MIME = {
    "jpeg": "image/jpeg",
    "png": "image/png",
    "gif": "image/gif",
    "webp": "image/webp",
}
_MIME_FORMAT = {mime_type: image_format for image_format, mime_type in _FORMAT_MIME.items()} | {
    "image/jpg": "jpeg",
    "image/pjpeg": "jpeg",
}


def media_limits(model) -> MediaLimits:
    while isinstance(model, RunnableBinding):
        model = model.bound
    if not isinstance(model, (ChatOpenAI, DeepSeekResponses)):
        return MediaLimits()

    endpoint = urlsplit(model.base_url if isinstance(model, DeepSeekResponses) else model.openai_api_base or "https://api.openai.com/v1")
    if endpoint.scheme != "https":
        return MediaLimits()

    if (
        isinstance(model, DeepSeekResponses)
        and endpoint.hostname == "api.deepseek.com"
        and model.model == "deepseek-flash"
    ):
        return MediaLimits(
            source_url=DEEPSEEK_RESPONSES_LIMITS_URL,
            checked_on=LIMITS_CHECKED_ON,
            supported_formats=("jpeg", "png", "gif", "webp"),
            max_images=600,
            max_inline_image_bytes=32 * 1024 * 1024,
            max_total_image_bytes=64 * 1024 * 1024,
            max_image_dimension_px=8192,
            dimension_threshold_count=15,
            dimension_threshold_px=4096,
            max_request_body_bytes=48 * 1024 * 1024,
        )

    if (
        isinstance(model, ChatOpenAI)
        and endpoint.hostname == "api.openai.com"
        and model.model_name in {"gpt-6-luna", "gpt-6.1-terra"}
    ):
        return MediaLimits(
            source_url=OPENAI_IMAGE_LIMITS_URL,
            checked_on=LIMITS_CHECKED_ON,
            supported_formats=("png", "jpeg", "webp", "gif"),
            max_images=1500,
            max_image_dimension_px=None,
            max_request_body_bytes=512 * 1024 * 1024,
        )

    return MediaLimits()


def _image_payload(block: Any, media_index: int) -> ImagePayload | None:
    if not isinstance(block, dict):
        return None

    block_type = block.get("type")
    if block_type == "image":
        data = block.get("data", block.get("base64"))
        mime_type = block.get("mime_type", block.get("mimeType"))
        if not isinstance(data, str):
            return ImagePayload(media_index, None, mime_type, None, False)
        try:
            decoded = base64.b64decode(data, validate=True)
        except (binascii.Error, ValueError):
            return ImagePayload(media_index, None, mime_type, None, False)
        return ImagePayload(media_index, decoded, mime_type, None, True)

    if block_type in {"image_url", "input_image"}:
        image = block.get("image_url")
        url = image.get("url") if isinstance(image, dict) else image
        if not isinstance(url, str):
            return ImagePayload(media_index, None, None, None, False)
        match = re.fullmatch(r"data:([^;,]+);base64,(.*)", url, flags=re.DOTALL)
        if match is None:
            return ImagePayload(media_index, None, None, url, True)
        try:
            decoded = base64.b64decode(match.group(2), validate=True)
        except (binascii.Error, ValueError):
            return ImagePayload(media_index, None, match.group(1), None, False)
        return ImagePayload(media_index, decoded, match.group(1), None, True)

    return None


def _image_format(data: bytes) -> tuple[str | None, int | None, int | None]:
    if data.startswith(b"BM"):
        return "bmp", None, None
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        if len(data) < 24 or data[12:16] != b"IHDR":
            return "png", None, None
        width, height = struct.unpack(">II", data[16:24])
        return "png", width, height
    if data.startswith((b"GIF87a", b"GIF89a")):
        if len(data) < 10:
            return "gif", None, None
        width, height = struct.unpack("<HH", data[6:10])
        return "gif", width, height
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "webp", None, None
    if not data.startswith(b"\xff\xd8"):
        return None, None, None

    index = 2
    while index + 4 <= len(data):
        if data[index] != 0xFF:
            index += 1
            continue
        while index < len(data) and data[index] == 0xFF:
            index += 1
        if index >= len(data):
            break
        marker = data[index]
        index += 1
        if marker in {0xD8, 0xD9} or 0xD0 <= marker <= 0xD7:
            continue
        if index + 2 > len(data):
            break
        segment_length = struct.unpack(">H", data[index : index + 2])[0]
        if segment_length < 2 or index + segment_length > len(data):
            break
        if marker in {
            0xC0,
            0xC1,
            0xC2,
            0xC3,
            0xC5,
            0xC6,
            0xC7,
            0xC9,
            0xCA,
            0xCB,
            0xCD,
            0xCE,
            0xCF,
        } and segment_length >= 7:
            height, width = struct.unpack(">HH", data[index + 3 : index + 7])
            return "jpeg", width, height
        index += segment_length
    return "jpeg", None, None


def image_payloads(blocks: list[Any]) -> tuple[ImagePayload, ...]:
    return tuple(
        payload
        for index, block in enumerate(blocks)
        if (payload := _image_payload(block, index)) is not None
    )


def check_media_limits(
    blocks: list[Any], *, limits: MediaLimits
) -> tuple[MediaLimitViolation, ...]:
    images = image_payloads(blocks)
    violations: list[MediaLimitViolation] = []
    if limits.max_images is not None and len(images) > limits.max_images:
        for image in images[limits.max_images :]:
            violations.append(
                MediaLimitViolation(
                    "provider_limit",
                    image.media_index,
                    "The provider's documented image-count limit was exceeded; this image was not sent.",
                )
            )

    inline_total = 0
    dimension_limit = (
        limits.dimension_threshold_px
        if limits.dimension_threshold_count is not None
        and len(images) >= limits.dimension_threshold_count
        else limits.max_image_dimension_px
    )
    for image in images:
        if not image.valid:
            violations.append(
                MediaLimitViolation(
                    "invalid_media",
                    image.media_index,
                    "The tool returned image data that could not be decoded; this image was not sent.",
                )
            )
            continue
        if image.url is not None:
            if (
                limits.source_url == DEEPSEEK_RESPONSES_LIMITS_URL
                and len(image.url) > 8192
            ):
                violations.append(
                    MediaLimitViolation(
                        "provider_limit",
                        image.media_index,
                        "The image URL exceeds the provider's documented URL limit; this image was not sent.",
                    )
                )
            continue

        assert image.data is not None
        actual_format, width, height = _image_format(image.data)
        if actual_format is None:
            violations.append(
                MediaLimitViolation(
                    "invalid_media",
                    image.media_index,
                    "The tool returned data that is not a recognized image; it was not sent.",
                )
            )
            continue
        if limits.supported_formats is not None and actual_format not in limits.supported_formats:
            violations.append(
                MediaLimitViolation(
                    "unsupported_media",
                    image.media_index,
                    "The image format is not supported by the selected provider; it was not sent.",
                )
            )
            continue
        if image.mime_type is not None:
            declared_format = _MIME_FORMAT.get(image.mime_type.lower())
            if declared_format is None:
                violations.append(
                    MediaLimitViolation(
                        "unsupported_media",
                        image.media_index,
                        "The image format is not supported by the selected provider; it was not sent.",
                    )
                )
                continue
            if declared_format != actual_format:
                violations.append(
                    MediaLimitViolation(
                        "invalid_media",
                        image.media_index,
                        "The image MIME type does not match its content; this image was not sent.",
                    )
                )
                continue
        if (
            limits.max_inline_image_bytes is not None
            and len(image.data) > limits.max_inline_image_bytes
        ):
            violations.append(
                MediaLimitViolation(
                    "provider_limit",
                    image.media_index,
                    "The image exceeds the provider's documented per-image limit; it was not sent.",
                )
            )
            continue
        if dimension_limit is not None and width is not None and height is not None:
            if width > dimension_limit or height > dimension_limit:
                violations.append(
                    MediaLimitViolation(
                        "provider_limit",
                        image.media_index,
                        "The image dimensions exceed the provider's documented limit; it was not sent.",
                    )
                )
                continue
        if limits.max_total_image_bytes is not None:
            inline_total += len(image.data)
            if inline_total > limits.max_total_image_bytes:
                violations.append(
                    MediaLimitViolation(
                        "provider_limit",
                        image.media_index,
                        "The provider's documented total inline-image limit was exceeded; this image was not sent.",
                    )
                )

    return tuple(violations)
