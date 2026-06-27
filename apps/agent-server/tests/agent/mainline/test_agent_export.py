import inspect

from app.agent.mainline.agent import make_agent


def test_make_agent_is_async_factory() -> None:
    assert inspect.iscoroutinefunction(make_agent)
