from __future__ import annotations

import re
from pathlib import PurePosixPath


class ArtifactPathError(ValueError):
    pass


_DRIVE = re.compile(r"^[A-Za-z]:")
_RESERVED = {
    "con",
    "prn",
    "aux",
    "nul",
    *(f"com{index}" for index in range(1, 10)),
    *(f"lpt{index}" for index in range(1, 10)),
}


def validate_relative_path(
    value: str | PurePosixPath,
    *,
    seen: set[str] | None = None,
    max_depth: int = 32,
) -> PurePosixPath:
    raw = str(value)
    if not raw or "\x00" in raw or "\\" in raw or raw.startswith("/") or _DRIVE.match(raw):
        raise ArtifactPathError("artifact path must be relative POSIX")
    parts = raw.split("/")
    if len(parts) > max_depth or any(part in {"", ".", ".."} for part in parts):
        raise ArtifactPathError("artifact path has invalid depth or segment")
    for part in parts:
        if ":" in part or part.endswith((".", " ")):
            raise ArtifactPathError("artifact path contains a Windows-unsafe segment")
        if part.split(".", 1)[0].casefold() in _RESERVED:
            raise ArtifactPathError("artifact path contains a reserved device name")
    normalized = PurePosixPath(*parts)
    collision_key = "/".join(part.casefold() for part in normalized.parts)
    if seen is not None:
        if collision_key in seen:
            raise ArtifactPathError("artifact path case-fold collision")
        seen.add(collision_key)
    return normalized
