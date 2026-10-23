"""Regression probes for the locked dev runtime; never open real session files."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest


def _isolated_probe(tmp_path: Path, code: str) -> None:
    environment = dict(os.environ)
    environment.pop("LANGGRAPH_DISABLE_FILE_PERSISTENCE", None)
    # Same in-memory sentinels as the official dev launcher; no DB connection.
    environment.update(REDIS_URI="fake", DATABASE_URI=":memory:")
    completed = subprocess.run(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_empty_live_checkpoint_store_remains_registered(tmp_path: Path) -> None:
    _isolated_probe(
        tmp_path,
        """
import weakref
from langgraph.checkpoint.memory import PersistentDict
from langgraph_runtime_inmem import _persistence as persistence

class OneTick:
    def __init__(self):
        self.ticks = 0
    def wait(self, timeout):
        self.ticks += 1
        return self.ticks > 1

store = PersistentDict(filename='empty-shard.pckl')
persistence._stores[store.filename] = weakref.ref(store)
persistence._flush_loop(OneTick())
assert persistence._stores.get(store.filename, lambda: None)() is store, (
    'live empty checkpoint shard was unregistered'
)
store['later-checkpoint'] = b'checkpoint-payload'
persistence._flush_loop(OneTick())
from pathlib import Path
assert Path(store.filename).is_file(), 'later checkpoint never flushed'
""",
    )


@pytest.mark.parametrize("keep_read_view", [False, True])
def test_state_read_keeps_live_shards_registered(
    tmp_path: Path, keep_read_view: bool
) -> None:
    _isolated_probe(
        tmp_path,
        f"""
import gc
from langgraph_runtime_inmem import checkpoint
from langgraph_runtime_inmem import _persistence as persistence

live = checkpoint.Checkpointer()
persistence.stop_flush_loop()
view = checkpoint.Checkpointer(unpack_hook=lambda code, data: data)
persistence.stop_flush_loop()
if not {keep_read_view!r}:
    del view
    gc.collect()
for name in ('storage', 'writes', 'blobs'):
    shard = getattr(live, name)
    registered = persistence._stores.get(shard.filename, lambda: None)()
    assert registered is shard, (
        f'state/history read replaced live {{name}} flush registration'
    )
""",
    )
