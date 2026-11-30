from __future__ import annotations

from pathlib import PurePosixPath

import pytest

from src.modules.knowledge.artifacts.path_policy import ArtifactPathError, validate_relative_path


@pytest.mark.parametrize(
    "value",
    [
        "../escape",
        "/absolute",
        "D:/private",
        "D:\\private",
        "//server/share",
        "\\\\server\\share",
        "\\\\?\\D:\\device",
        "safe/file:stream",
        "safe/CON.txt",
        "safe/NUL",
        "safe/trailing.",
        "safe/trailing ",
        "safe//empty",
    ],
)
def test_rejects_cross_platform_unsafe_paths(value: str) -> None:
    with pytest.raises(ArtifactPathError):
        validate_relative_path(value)


def test_returns_normalized_posix_path_and_rejects_casefold_collision() -> None:
    seen: set[str] = set()
    assert validate_relative_path("mineru/data.json", seen=seen) == PurePosixPath(
        "mineru/data.json"
    )
    with pytest.raises(ArtifactPathError, match="collision"):
        validate_relative_path("MINERU/DATA.JSON", seen=seen)
