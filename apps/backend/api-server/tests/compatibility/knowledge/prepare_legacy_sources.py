"""Manual, offline source generation for the reviewed LibreOffice legacy fixtures.

Run with an explicitly chosen empty directory, then use the official conversion
filters recorded in README.md. Never run the converter during default tests.
"""

from pathlib import Path

from tests.compatibility.knowledge.fixtures import BODY_LINES, TABLE_ROWS, make_format


def prepare(directory: Path) -> None:
    from docx import Document

    directory.mkdir(parents=True, exist_ok=False)
    # LibreOffice 25.2.3's DOC export flattens this generator's OOXML table.
    # Use explicit, readable rows for the DOC format canary; rich PDF is the
    # independent table-schema canary. Do not mislabel conversion loss as parsing.
    document = Document()
    document.core_properties.author = "Synthetic fixture generator"
    document.core_properties.last_modified_by = "Synthetic fixture generator"
    document.add_heading("Synthetic steel beam assessment", 0)
    for line in BODY_LINES:
        document.add_paragraph(line)
    for row in TABLE_ROWS:
        document.add_paragraph(" | ".join(row))
    document.save(directory / "synthetic.docx")
    for kind in ("pptx", "xlsx"):
        make_format({"extension": "." + kind, "generator": kind}, directory)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    prepare(parser.parse_args().directory)
