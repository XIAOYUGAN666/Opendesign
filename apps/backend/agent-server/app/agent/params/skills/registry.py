"""Agent-owned skill activation and immutable, validated Host snapshots."""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import os
import re
import shutil
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel


class SkillRuntimeError(Exception):
    def __init__(self, category: str):
        self.category = category
        super().__init__(category)


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=to_camel, populate_by_name=True)


class SkillFileV1(Contract):
    relative_path: str = Field(min_length=1, max_length=255)
    digest: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    content_base64: str

    @field_validator("relative_path")
    @classmethod
    def valid_path(cls, value: str) -> str:
        parts = value.split("/")
        if (len(parts) > 8 or any(not part or part in {".", ".."} for part in parts)
                or any(char in value for char in "\\:\x00") or value.startswith("/")):
            raise ValueError("invalid relative path")
        return value


class HostSkillV1(Contract):
    id: str = Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")
    digest: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    source: Literal["bundled", "local"]
    trusted: bool
    files: list[SkillFileV1] = Field(min_length=1, max_length=256)


class SkillHostSnapshotV1(Contract):
    schema_version: Literal[1]
    host_generation: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9-]{0,63}$")
    revision: int = Field(ge=0)
    skills: list[HostSkillV1] = Field(max_length=256)


class SkillActivationUpdateV1(Contract):
    expected_revision: int = Field(ge=0)
    enabled: bool


class SkillActivationItemV1(Contract):
    id: str = Field(pattern=r"^[a-z][a-z0-9-]{0,63}$")
    digest: str = Field(pattern=r"^sha256:[0-9a-f]{64}$")
    synced: bool
    enabled: bool


class SkillActivationStatusV1(Contract):
    schema_version: Literal[1]
    revision: int = Field(ge=0)
    host_generation: str | None
    host_revision: int | None
    skills: list[SkillActivationItemV1]


def _digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _decode(skill: HostSkillV1) -> dict[str, bytes]:
    if skill.source == "bundled" and not skill.trusted:
        raise SkillRuntimeError("trustRequired")
    decoded: dict[str, bytes] = {}
    total = 0
    inventory = []
    for file in skill.files:
        if file.relative_path in decoded:
            raise SkillRuntimeError("invalidRequest")
        try:
            content = base64.b64decode(file.content_base64, validate=True)
        except (ValueError, binascii.Error) as error:
            raise SkillRuntimeError("invalidRequest") from error
        total += len(content)
        if total > 8 * 1024 * 1024 or (file.relative_path == "SKILL.md" and len(content) > 512 * 1024):
            raise SkillRuntimeError("requestTooLarge")
        if _digest(content) != file.digest:
            raise SkillRuntimeError("digestMismatch")
        decoded[file.relative_path] = content
        inventory.append({"relativePath": file.relative_path, "sha256": file.digest, "sizeBytes": len(content)})
    if "SKILL.md" not in decoded:
        raise SkillRuntimeError("invalidRequest")
    try:
        frontmatter = decoded["SKILL.md"].decode("utf-8").split("---", 2)[1]
    except (UnicodeDecodeError, IndexError) as error:
        raise SkillRuntimeError("invalidRequest") from error
    if f"name: {skill.id}" not in frontmatter.splitlines():
        raise SkillRuntimeError("invalidRequest")
    inventory.sort(key=lambda item: str(item["relativePath"]))
    encoded = json.dumps(inventory, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if _digest(encoded) != skill.digest:
        raise SkillRuntimeError("digestMismatch")
    return decoded


class SkillRuntimeRegistry:
    def __init__(self, root: Path):
        self._root = root
        self._lock = threading.RLock()
        self._snapshot: SkillHostSnapshotV1 | None = None
        self._contents: dict[str, dict[str, bytes]] = {}
        self._revision = 0
        self._enabled: dict[str, str] = {}
        state_file = root / "activation.v1.json"
        if state_file.exists():
            try:
                data = json.loads(state_file.read_text(encoding="utf-8"))
                if data["schemaVersion"] != 1 or not isinstance(data["revision"], int):
                    raise ValueError("invalid state")
                self._revision = data["revision"]
                self._enabled = dict(data["enabled"])
            except (OSError, ValueError, KeyError, TypeError) as error:
                raise SkillRuntimeError("invalidState") from error

    def _persist(self, revision: int, enabled: dict[str, str]) -> None:
        self._root.mkdir(parents=True, exist_ok=True)
        temporary = self._root / ("activation-" + uuid4().hex + ".tmp")
        data = {"schemaVersion": 1, "revision": revision, "enabled": enabled}
        with temporary.open("x", encoding="utf-8") as file:
            json.dump(data, file, separators=(",", ":"))
            file.flush()
            import os
            os.fsync(file.fileno())
        temporary.replace(self._root / "activation.v1.json")

    def publish(self, value: SkillHostSnapshotV1) -> dict:
        decoded: dict[str, dict[str, bytes]] = {}
        for skill in value.skills:
            if skill.id in decoded:
                raise SkillRuntimeError("invalidRequest")
            decoded[skill.id] = _decode(skill)
        with self._lock:
            if self._snapshot and self._snapshot.host_generation == value.host_generation:
                if value.revision < self._snapshot.revision:
                    raise SkillRuntimeError("revisionConflict")
                if value.revision == self._snapshot.revision and value != self._snapshot:
                    raise SkillRuntimeError("revisionConflict")
            allowed = {skill.id: skill.digest for skill in value.skills if skill.trusted}
            retained = {skill_id: digest for skill_id, digest in self._enabled.items()
                        if allowed.get(skill_id) == digest}
            if retained != self._enabled:
                self._persist(self._revision + 1, retained)
                self._revision += 1
                self._enabled = retained
            self._snapshot = value
            self._contents = decoded
            return self.status()

    def status(self) -> dict:
        with self._lock:
            snapshot = self._snapshot
            return SkillActivationStatusV1.model_validate({
                "schemaVersion": 1,
                "revision": self._revision,
                "hostGeneration": snapshot.host_generation if snapshot else None,
                "hostRevision": snapshot.revision if snapshot else None,
                "skills": [
                    {"id": skill.id, "digest": skill.digest, "synced": True,
                     "enabled": skill.trusted and self._enabled.get(skill.id) == skill.digest}
                    for skill in snapshot.skills
                ] if snapshot else [],
            }).model_dump(by_alias=True)

    def activate(self, skill_id: str, expected_revision: int, enabled: bool) -> dict:
        with self._lock:
            if expected_revision != self._revision:
                raise SkillRuntimeError("revisionConflict")
            snapshot = self._snapshot
            if snapshot is None:
                raise SkillRuntimeError("unavailable")
            skill = next((item for item in snapshot.skills if item.id == skill_id), None)
            if skill is None:
                raise SkillRuntimeError("unknownSkill")
            if enabled and not skill.trusted:
                raise SkillRuntimeError("trustRequired")
            next_enabled = dict(self._enabled)
            if enabled:
                next_enabled[skill_id] = skill.digest
            else:
                next_enabled.pop(skill_id, None)
            self._persist(self._revision + 1, next_enabled)
            self._revision += 1
            self._enabled = next_enabled
            return self.status()

    def active_files(self) -> dict[str, dict[str, bytes]]:
        with self._lock:
            if self._snapshot is None:
                return {}
            return {
                skill.id: dict(self._contents[skill.id])
                for skill in self._snapshot.skills
                if skill.trusted and self._enabled.get(skill.id) == skill.digest
            }

    def make_run_snapshot(self) -> SkillRunSnapshot:
        with self._lock:
            active = self.active_files()
            activation_revision = self._revision
        parent = self._root / "run-snapshots"
        parent.mkdir(parents=True, exist_ok=True)
        root = parent / uuid4().hex
        root.mkdir()
        for skill_id, files in active.items():
            for relative, content in files.items():
                target = root / skill_id / Path(*relative.split("/"))
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open("xb") as file:
                    file.write(content)
                    file.flush()
                    os.fsync(file.fileno())
        return SkillRunSnapshot(root=root, activation_revision=activation_revision, parent=parent)

    def empty_root(self) -> Path:
        root = self._root / "empty"
        root.mkdir(parents=True, exist_ok=True)
        return root


@dataclass(frozen=True)
class SkillRunSnapshot:
    root: Path
    activation_revision: int
    parent: Path

    def close(self) -> None:
        # The root is generated by this registry and must remain inside its private projection parent.
        if self.root.parent != self.parent or not re.fullmatch(r"[0-9a-f]{32}", self.root.name):
            raise SkillRuntimeError("invalidState")
        shutil.rmtree(self.root)


_registry: SkillRuntimeRegistry | None = None
_registry_lock = threading.Lock()


def get_skill_runtime_registry() -> SkillRuntimeRegistry:
    global _registry
    with _registry_lock:
        if _registry is None:
            configured = os.environ.get("AGENT_SERVER_STATE_DIR")
            state_root = Path(configured) if configured else Path.cwd() / ".langgraph_api"
            _registry = SkillRuntimeRegistry(state_root / "skills")
        return _registry
