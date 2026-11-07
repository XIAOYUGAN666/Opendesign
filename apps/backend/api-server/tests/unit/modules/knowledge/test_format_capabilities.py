from pathlib import Path

import pytest

from src.modules.knowledge.representation.formats import format_for_name, resolve_format
from tests.compatibility.knowledge.fixtures import format_rows, make_format


@pytest.mark.parametrize("row", format_rows(), ids=lambda row: row["extension"])
def test_mineru_format_uses_verified_signature_and_parser_route(row, tmp_path):
    path = make_format(row, tmp_path)
    result = resolve_format(path)
    assert result is not None
    assert result.extension == row["extension"]
    assert result.parser_route == (
        "MinerU-HTML" if row["extension"] in {".html", ".htm"} else "vlm"
    )
    assert result.mime_type
    assert format_for_name(path.name.upper()) == result


@pytest.mark.parametrize(
    ("actual", "pretending"), [(".docx", ".pptx"), (".xls", ".doc"), (".png", ".jpg")]
)
def test_file_renamed_to_another_supported_format_is_rejected(actual, pretending, tmp_path):
    row = next(row for row in format_rows() if row["extension"] == actual)
    source = make_format(row, tmp_path)
    renamed = source.rename(source.with_suffix(pretending))
    assert resolve_format(renamed) is None


def test_unknown_extension_cannot_select_a_mineru_route():
    assert format_for_name("document.exe") is None
    assert resolve_format(Path("document.exe")) is None
