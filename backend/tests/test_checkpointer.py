from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver

from app.state.checkpointer import get_checkpointer, reset_checkpointer_for_tests


def test_checkpointer_memory_backend(monkeypatch):
    monkeypatch.setenv("CHECKPOINTER_BACKEND", "memory")
    reset_checkpointer_for_tests()

    checkpointer = get_checkpointer()

    assert isinstance(checkpointer, InMemorySaver)


def test_checkpointer_sqlite_backend(monkeypatch, tmp_path):
    monkeypatch.setenv("CHECKPOINTER_BACKEND", "sqlite")
    monkeypatch.setenv("CHECKPOINTER_SQLITE_PATH", str(tmp_path / "checkpoints.sqlite"))
    reset_checkpointer_for_tests()

    checkpointer = get_checkpointer()

    assert isinstance(checkpointer, SqliteSaver)
    reset_checkpointer_for_tests()
