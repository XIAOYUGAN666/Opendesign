from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfWriter

from app.modules.attachments.converters import convert_image, convert_pdf, convert_text
from app.modules.attachments.model_capabilities import AttachmentCapabilityRegistry
from app.modules.attachments.validation import (
    MAX_SINGLE_FILE_BYTES,
    MAX_TOTAL_BYTES,
    validate_upload,
)


def test_validate_upload_rejects_svg_even_when_mime_claims_image():
    with pytest.raises(ValueError, match="unsupported"):
        validate_upload(
            filename="icon.svg",
            mime_type="image/svg+xml",
            data=b"<svg></svg>",
            current_count=0,
            current_total_bytes=0,
        )


def test_validate_upload_rejects_riff_file_when_webp_marker_is_missing():
    with pytest.raises(ValueError, match="signature"):
        validate_upload(
            filename="fake.webp",
            mime_type="image/webp",
            data=b"RIFF\x00\x00\x00\x00WAVE",
            current_count=0,
            current_total_bytes=0,
        )


def test_validate_upload_accepts_webp_signature():
    result = validate_upload(
        filename="image.webp",
        mime_type="image/webp",
        data=b"RIFF\x00\x00\x00\x00WEBP" + b"payload",
        current_count=0,
        current_total_bytes=0,
    )

    assert result.kind == "image"
    assert result.normalized_mime_type == "image/webp"


def test_validate_upload_normalizes_mime_case_and_parameters():
    result = validate_upload(
        filename="image.png",
        mime_type="IMAGE/PNG; charset=binary",
        data=b"\x89PNG\r\n\x1a\npayload",
        current_count=0,
        current_total_bytes=0,
    )

    assert result.kind == "image"
    assert result.normalized_mime_type == "image/png"


def test_validate_upload_accepts_markdown_plain_text_alias():
    result = validate_upload(
        filename="notes.md",
        mime_type="text/plain; charset=utf-8",
        data=b"# Notes\n",
        current_count=0,
        current_total_bytes=0,
    )

    assert result.kind == "text"
    assert result.normalized_mime_type == "text/markdown"


def test_validate_upload_rejects_binary_markdown_without_mime():
    with pytest.raises(ValueError, match="binary|utf-8"):
        validate_upload(
            filename="notes.md",
            mime_type="",
            data=b"\xff\xfe\x00\x00",
            current_count=0,
            current_total_bytes=0,
        )


def test_validate_upload_rejects_binary_text_without_mime():
    with pytest.raises(ValueError, match="binary|text"):
        validate_upload(
            filename="notes.txt",
            mime_type="",
            data=b"\x00\x01\x02",
            current_count=0,
            current_total_bytes=0,
        )


@pytest.mark.parametrize(
    ("filename", "mime_type", "data"),
    [
        ("fake.png", "image/png", b"not-png"),
        ("fake.jpg", "image/jpeg", b"not-jpeg"),
        ("fake.pdf", "application/pdf", b"not-pdf"),
    ],
)
def test_validate_upload_rejects_signature_spoofing(filename: str, mime_type: str, data: bytes):
    with pytest.raises(ValueError, match="signature"):
        validate_upload(
            filename=filename,
            mime_type=mime_type,
            data=data,
            current_count=0,
            current_total_bytes=0,
        )


def test_validate_upload_rejects_attachment_count_limit():
    with pytest.raises(ValueError, match="too many"):
        validate_upload(
            filename="notes.txt",
            mime_type="text/plain",
            data=b"hello",
            current_count=5,
            current_total_bytes=0,
        )


def test_validate_upload_rejects_single_file_limit():
    with pytest.raises(ValueError, match="single attachment too large"):
        validate_upload(
            filename="notes.txt",
            mime_type="text/plain",
            data=b"x" * (MAX_SINGLE_FILE_BYTES + 1),
            current_count=0,
            current_total_bytes=0,
        )


def test_validate_upload_rejects_total_file_limit():
    with pytest.raises(ValueError, match="attachment total too large"):
        validate_upload(
            filename="notes.txt",
            mime_type="text/plain",
            data=b"x",
            current_count=0,
            current_total_bytes=MAX_TOTAL_BYTES,
        )


def test_convert_image_generates_thumbnail(tmp_path: Path):
    original = tmp_path / "original.png"
    thumbnail = tmp_path / "thumb.png"
    Image.new("RGB", (320, 160), "red").save(original)

    result = convert_image(original, thumbnail)

    assert result.kind == "image"
    assert result.thumbnail_path == thumbnail
    assert thumbnail.exists()
    with Image.open(thumbnail) as image:
        assert image.width <= 256
        assert image.height <= 256


def test_convert_image_saves_png_even_with_jpg_thumbnail_path(tmp_path: Path):
    original = tmp_path / "original.png"
    thumbnail = tmp_path / "thumb.jpg"
    Image.new("RGBA", (320, 160), (255, 0, 0, 128)).save(original)

    result = convert_image(original, thumbnail)

    assert result.thumbnail_path == thumbnail
    with Image.open(thumbnail) as image:
        assert image.format == "PNG"
        assert image.width <= 256
        assert image.height <= 256


def test_convert_image_rejects_in_place_thumbnail(tmp_path: Path):
    original = tmp_path / "original.png"
    Image.new("RGB", (320, 160), "red").save(original)

    with pytest.raises(ValueError, match="same path"):
        convert_image(original, original)


def test_convert_text_rejects_over_budget(tmp_path: Path):
    text_path = tmp_path / "notes.md"
    text_path.write_text("A" * 20, encoding="utf-8")

    with pytest.raises(ValueError, match="too long"):
        convert_text(text_path, max_chars=10)


def test_convert_pdf_rejects_pdf_without_extractable_text(tmp_path: Path):
    pdf_path = tmp_path / "blank.pdf"
    writer = PdfWriter()
    writer.add_blank_page(width=72, height=72)
    with pdf_path.open("wb") as file:
        writer.write(file)

    with pytest.raises(ValueError, match="no extractable text"):
        convert_pdf(pdf_path, max_pages=5, max_chars=1000)


def test_model_capability_registry_lists_supported_models():
    registry = AttachmentCapabilityRegistry.from_policy(
        {
            "models": {
                "openai:gpt-5.4-mini": {
                    "image": False,
                    "pdf": False,
                    "text": True,
                    "max_text_chars": 1000,
                },
                "openai:gpt-4.1": {
                    "image": True,
                    "pdf": True,
                    "text": True,
                    "max_text_chars": 80000,
                },
            }
        },
        default_model="openai:gpt-5.4-mini",
    )

    assert registry.default_model.name == "openai:gpt-5.4-mini"
    assert registry.supporting_models("pdf") == ["openai:gpt-4.1"]


def test_model_capability_registry_does_not_synthesize_missing_configured_default():
    registry = AttachmentCapabilityRegistry.from_policy(
        {
            "models": {
                "openai:gpt-4.1": {
                    "image": True,
                    "pdf": True,
                    "text": False,
                    "max_text_chars": 80000,
                },
            }
        },
        default_model="openai:gpt-5.4-mini",
    )

    assert registry.default_model.name == "openai:gpt-5.4-mini"
    assert registry.default_model.text is False
    assert registry.for_model("openai:gpt-5.4-mini") is None
    assert registry.supporting_models("text") == []
    assert {model["name"] for model in registry.to_dict()["models"]} == {"openai:gpt-4.1"}


def test_model_capability_registry_keeps_legacy_default_when_policy_is_empty():
    registry = AttachmentCapabilityRegistry.from_policy({}, default_model="openai:gpt-5.4-mini")

    assert registry.default_model.name == "openai:gpt-5.4-mini"
    assert registry.default_model.text is True
    assert registry.supporting_models("text") == ["openai:gpt-5.4-mini"]


def test_model_capability_registry_empty_configured_models_fail_closed():
    registry = AttachmentCapabilityRegistry.from_policy(
        {"models": {}},
        default_model="openai:gpt-5.4-mini",
    )

    assert registry.default_model.name == "openai:gpt-5.4-mini"
    assert registry.default_model.text is False
    assert registry.for_model("openai:gpt-5.4-mini") is None
    assert registry.to_dict()["models"] == []
