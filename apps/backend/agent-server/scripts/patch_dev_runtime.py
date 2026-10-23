"""Install-time, exact-source backport for the locked local dev runtime only."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import os
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

VERSION = "0.34.0"
# https://github.com/langchain-ai/langgraph/issues/8298
# These are the only changed lines. No serializer, schema or checkpoint migration.

@dataclass(frozen=True)
class Patch:
    name: str
    before_sha256: str
    after_sha256: str
    old: bytes
    new: bytes


PATCHES = (
    Patch(
        "_persistence.py",
        "d21fc72d7734efd4c6d2b5e88908c808f64b8610694ec999d8f1bc51b079618e",
        "de7c9b27b16216dfa9f17f8fb2bd5093a1637c3dee1e27a92d881ae7a46a2c4f",
        b"if store := _stores[store_key]():",
        b"if (store := _stores[store_key]()) is not None:",
    ),
    Patch(
        "checkpoint.py",
        "616ca90a6c0292e1b7bdb80a877e929eeae08a0e6f5f28de2f470e39f87e8643",
        "7860458319eace46bcb4769d7bec14a9f8c66472e3787c60bb2c14c805959dfa",
        b"serde=Serializer(__unpack_ext_hook__=ext_hook),\n"
        b"            __persistence_hook__=register_persistent_dict,",
        b"serde=Serializer(__unpack_ext_hook__=ext_hook),\n"
        b"            __persistence_hook__=None,",
    ),
)


def prepare_patches(
    package: Path, version: str, patches: tuple[Patch, ...]
) -> list[tuple[Path, bytes]]:
    if version != VERSION:
        raise ValueError("unsupported dev runtime version; review the backport")
    prepared = []
    for patch in patches:
        target = package / patch.name
        if target.is_symlink() or target.resolve().parent != package.resolve():
            raise ValueError("refusing linked dev runtime source")
        source = target.read_bytes()
        digest = hashlib.sha256(source).hexdigest()
        if digest == patch.after_sha256:
            continue
        if digest != patch.before_sha256 or source.count(patch.old) != 1:
            raise ValueError("unexpected dev runtime source digest; no files changed")
        repaired = source.replace(patch.old, patch.new)
        if hashlib.sha256(repaired).hexdigest() != patch.after_sha256:
            raise ValueError("unexpected repaired source digest; no files changed")
        prepared.append((target, repaired))
    return prepared


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="apply verified backport")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    environment = root / ".venv"
    if environment.is_symlink() or environment.is_junction():
        raise ValueError("refusing linked project environment")
    if Path(sys.prefix).resolve() != environment.resolve():
        raise ValueError("use only the Agent Server project interpreter")
    distribution = importlib.metadata.distribution("langgraph-runtime-inmem")
    package = Path(distribution.locate_file("langgraph_runtime_inmem")).resolve()
    if not package.is_relative_to(environment.resolve()):
        raise ValueError("dev runtime is outside the project environment")

    from app.workspace_runtime.sandbox.owner_lock import AgentSandboxOwnerLock

    owner = AgentSandboxOwnerLock.acquire(root / ".langgraph_api")
    try:
        prepared = prepare_patches(package, distribution.version, PATCHES)
        if prepared and not args.apply:
            raise ValueError("dev runtime backport required; stop servers and use --apply")
        for target, repaired in prepared:
            # All inputs were verified before writing. A repeated install accepts
            # exact patched bytes, including after an interrupted two-file install.
            with tempfile.NamedTemporaryFile(dir=package, delete=False) as output:
                temporary = Path(output.name)
                output.write(repaired)
                output.flush()
                os.fsync(output.fileno())
            try:
                os.replace(temporary, target)
            finally:
                temporary.unlink(missing_ok=True)
        if prepare_patches(package, distribution.version, PATCHES):
            raise ValueError("dev runtime backport verification failed")
        print("Verified locked dev runtime backport: 0.34.0 (2 source lines).")
    finally:
        owner.release()


if __name__ == "__main__":
    main()
