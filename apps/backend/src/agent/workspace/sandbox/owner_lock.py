from __future__ import annotations

import os
from pathlib import Path
from typing import BinaryIO


class AgentSandboxOwnerLockError(RuntimeError):
    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


class AgentSandboxOwnerLock:
    """Hold one OS-level owner lock for a LangGraph runtime state directory."""

    _FILE_NAME = "agent-runtime-owner.lock"

    def __init__(self, file: BinaryIO) -> None:
        self._file = file
        self._released = False

    @classmethod
    def acquire(cls, state_dir: Path) -> AgentSandboxOwnerLock:
        try:
            state_dir.mkdir(parents=True, exist_ok=True)
            descriptor = os.open(
                state_dir / cls._FILE_NAME,
                os.O_RDWR | os.O_CREAT,
                0o600,
            )
            file = os.fdopen(descriptor, "r+b")
        except OSError as error:
            raise AgentSandboxOwnerLockError("AGENT_SANDBOX_OWNER_UNAVAILABLE") from error

        try:
            file.seek(0, os.SEEK_END)
            if file.tell() == 0:
                file.write(b"\0")
                file.flush()
            file.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except (ImportError, OSError) as error:
            file.close()
            category = (
                "AGENT_SANDBOX_OWNER_ACTIVE"
                if isinstance(error, OSError)
                else "AGENT_SANDBOX_OWNER_UNAVAILABLE"
            )
            raise AgentSandboxOwnerLockError(category) from error
        return cls(file)

    def release(self) -> None:
        if self._released:
            return
        self._released = True
        try:
            self._file.seek(0)
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(self._file.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(self._file.fileno(), fcntl.LOCK_UN)
        finally:
            self._file.close()

    def __enter__(self) -> AgentSandboxOwnerLock:
        return self

    def __exit__(self, *_: object) -> None:
        self.release()
