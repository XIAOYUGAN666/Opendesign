import pytest

from src.modules.knowledge.retrieval.observability import RetrievalObserver, RetrievalStageEvent


def test_events_have_only_low_cardinality_fields_and_no_sensitive_payload() -> None:
    events: list[RetrievalStageEvent] = []
    observer = RetrievalObserver(events.append)
    with observer.stage("embedding", count=lambda: 2):
        pass
    assert len(events) == 1
    assert set(events[0].__dataclass_fields__) == {"stage", "status", "elapsed_ms", "count"}
    assert events[0].stage == "embedding"
    assert events[0].status == "ok"
    assert events[0].elapsed_ms >= 0
    assert events[0].count == 2


def test_failure_event_preserves_exception_without_exposing_details() -> None:
    events: list[RetrievalStageEvent] = []
    observer = RetrievalObserver(events.append)
    with pytest.raises(ValueError, match="secret fixture"), observer.stage("qdrant"):
        raise ValueError("secret fixture")
    assert events[0].status == "error"
    assert events[0].count == 0
    assert "secret fixture" not in repr(events[0])
