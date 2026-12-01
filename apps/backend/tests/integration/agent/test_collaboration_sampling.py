"""One LangChain graph invocation replans before any superseded tool executes."""

import asyncio
import json
from uuid import uuid4

import httpx
import pytest
from langchain.agents import create_agent
from langchain_core.messages import HumanMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.store.memory import InMemoryStore

from src.agent.middleware.runtime.model import CollaborationSamplingMiddleware, RootPauseMiddleware
from src.agent.models.responses_item_stream import ProviderStreamFailed
from src.agent.subagents.collaboration.tasks import MailboxMessage, MessageKind, TaskRepository
from tests.fixtures.responses.wire import response_for_request


def response(id, *output):
    return {
        "id": id, "object": "response", "created_at": 1793212800,
        "status": "completed", "model": "gpt-6-luna", "output": list(output),
    }


def text(id, phase, content):
    return {
        "id": id, "type": "message", "role": "assistant", "status": "completed", "phase": phase,
        "content": [{"type": "output_text", "text": content, "annotations": []}],
    }


def call(id, call_id, value):
    return {
        "id": id, "type": "function_call", "status": "completed", "call_id": call_id,
        "name": "capture", "arguments": json.dumps({"value": value}),
    }


async def test_same_run_contains_followup_and_no_stale_dispatch(tmp_path):
    repository = TaskRepository(InMemoryStore(), coordination_path=tmp_path / "journal")
    await repository.initialize_coordination()
    root = await repository.register_team(uuid4(), uuid4(), 1)
    child = await repository.reserve_spawn(root, "review", uuid4(), uuid4())
    await repository.commit_spawn(child)
    turn = await repository.reserve_turn(child, uuid4())

    requests = []
    executed = []

    @tool
    async def capture(value: str):
        """Record a sample value."""
        executed.append(value)
        return "recorded"

    async def provider(request):
        payload = json.loads(request.content)
        requests.append(payload)
        if len(requests) == 1:
            await repository.enqueue(MailboxMessage(uuid4(), root, child, MessageKind.FOLLOWUP, "Use the new value"))
            data = response("resp_old", text("msg_note", "commentary", "Evaluating"), call("fc_old", "call_old", "old"))
        elif len(requests) == 2:
            data = response("resp_new", call("fc_new", "call_new", "new"))
        else:
            assert len(requests) == 3
            data = response("resp_done", text("msg_done", "final_answer", "Done"))
        return response_for_request(request, data)

    async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
        model = ChatOpenAI(
            model="gpt-6-luna", api_key="fixture-only", http_async_client=client,
            use_responses_api=True, output_version="responses/v1", max_retries=0,
        )
        graph = create_agent(
            model, [capture], middleware=[CollaborationSamplingMiddleware(repository, turn)],
            checkpointer=InMemorySaver(),
        )
        config = {"configurable": {"thread_id": str(child.thread_id)}}
        state = await graph.ainvoke({"messages": [HumanMessage("Start")]}, config=config, durability="sync")
    assert executed == ["new"]
    assert len(requests) == 3 and all(request["stream"] for request in requests)
    assert "Use the new value" in str(requests[1]["input"])
    assert "call_old" in str(requests[1]["input"])
    assert any(isinstance(m, ToolMessage) and m.tool_call_id == "call_old" and m.status == "error" for m in state["messages"])
    assert [m.text for m in state["messages"]].count("Use the new value") == 1
    assert state["messages"][-1].text == "Done"
    assert (await repository.assign_pending(turn)).entries == ()


@pytest.mark.parametrize("supplement", [False, True])
async def test_root_pause_continues_the_same_run(tmp_path, supplement):
    repository = TaskRepository(InMemoryStore(), coordination_path=tmp_path / "journal")
    await repository.initialize_coordination()
    root = await repository.register_team(uuid4(), uuid4(), 1)
    physical_id = uuid4()
    turn = await repository.track_root_run(root, uuid4(), physical_id, steerable=True)
    requests = []
    executed = []

    @tool
    async def capture(value: str):
        """Record a proposed value."""
        executed.append(value)
        return "recorded"

    async def provider(request):
        requests.append(json.loads(request.content))
        if len(requests) == 1:
            assert await repository.set_root_pause(turn, physical_id, True) == "pausing"
            data = response(
                "resp_paused",
                call("fc_old", "call_old", "old") if supplement
                else text("msg_progress", "commentary", "Paused here"),
            )
        else:
            data = response("resp_done", text("msg_done", "final_answer", "Done"))
        return response_for_request(request, data)

    async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
        model = ChatOpenAI(
            model="gpt-6-luna", api_key="fixture-only", http_async_client=client,
            use_responses_api=True, output_version="responses/v1", max_retries=0,
        )
        graph = create_agent(model, [capture], middleware=[
            RootPauseMiddleware(repository, turn),
            CollaborationSamplingMiddleware(repository, turn, pausable=True),
        ])
        config = {"configurable": {"thread_id": str(root.thread_id), "run_id": str(physical_id)}}
        async with asyncio.timeout(5), asyncio.TaskGroup() as group:
            run = group.create_task(graph.ainvoke({"messages": [HumanMessage("Start")]}, config=config))
            while await repository.root_pause_state(turn) != "paused":
                await asyncio.sleep(0.01)
            assert not run.done() and len(requests) == 1
            assert await repository.active_root_runs() == ((turn, physical_id),)
            if supplement:
                await repository.enqueue_steer(root, turn, uuid4(), "Use the updated requirement")
            else:
                assert await repository.set_root_pause(turn, physical_id, False) == "running"
            state = await run

    assert len(requests) == 2
    assert executed == []
    assert ("Use the updated requirement" in str(requests[1]["input"])) == supplement
    assert state["messages"][-1].text == "Done"
    assert await repository.active_root_runs() == ()


async def test_final_retained_defers_mail_until_eligible_next_round(tmp_path):
    repository = TaskRepository(InMemoryStore(), coordination_path=tmp_path / "journal")
    await repository.initialize_coordination()
    root = await repository.register_team(uuid4(), uuid4(), 1)
    child = await repository.reserve_spawn(root, "review", uuid4(), uuid4())
    await repository.commit_spawn(child)
    turn = await repository.reserve_turn(root, uuid4())
    mail = MailboxMessage(uuid4(), child, root, MessageKind.MESSAGE, "Queue from child")
    requests = []

    async def provider(request):
        requests.append(json.loads(request.content))
        match len(requests):
            case 1:
                await repository.enqueue(mail)
                data = response(
                    "resp_first", text("msg_partial", "commentary", "Partial"),
                    text("msg_final", "final_answer", "Final"),
                )
            case 2:
                data = response("resp_next", text("msg_boundary", "commentary", "Continuing"))
            case _:
                data = response("resp_replanned", text("msg_updated", "final_answer", "New final"))
        return response_for_request(request, data)

    async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
        model = ChatOpenAI(
            model="gpt-6-luna", api_key="fixture-only", http_async_client=client,
            use_responses_api=True, output_version="responses/v1", max_retries=0,
        )
        checkpoint = InMemorySaver()
        config = {"configurable": {"thread_id": str(root.thread_id)}}
        first = create_agent(model, [], middleware=[CollaborationSamplingMiddleware(repository, turn)], checkpointer=checkpoint)
        values = await first.ainvoke({"messages": [HumanMessage("First")]}, config=config, durability="sync")
        assert values["messages"][-1].text == "Final"
        assert len(requests) == 1
        assert await repository.has_pending(turn)
        await repository.finalize_turn(turn)
        second_turn = await repository.reserve_turn(root, uuid4())
        second = create_agent(model, [], middleware=[CollaborationSamplingMiddleware(repository, second_turn)], checkpointer=checkpoint)
        values = await second.ainvoke({"messages": [HumanMessage("Next")]}, config=config, durability="sync")
    assert "Next" in str(requests[1]["input"])
    assert "Queue from child" not in str(requests[1]["input"])
    assert "Queue from child" in str(requests[2]["input"])
    assert [m.text for m in values["messages"]].count("Queue from child") == 1


async def test_terminal_model_error_retains_completed_output_and_unread_mail(tmp_path):
    repository = TaskRepository(InMemoryStore(), coordination_path=tmp_path / "journal")
    await repository.initialize_coordination()
    root = await repository.register_team(uuid4(), uuid4(), 1)
    child = await repository.reserve_spawn(root, "review", uuid4(), uuid4())
    await repository.commit_spawn(child)
    turn = await repository.reserve_turn(child, uuid4())
    mail = MailboxMessage(uuid4(), root, child, MessageKind.MESSAGE, "Remain queued")

    async def provider(request):
        await repository.enqueue(mail)
        data = response("resp_error", text("msg_note", "commentary", "Saved before failure"))
        data["status"] = "failed"
        data["error"] = {"code": "invalid_prompt", "message": "fixture failure"}
        return response_for_request(request, data)

    async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
        model = ChatOpenAI(
            model="gpt-6-luna", api_key="fixture-only", http_async_client=client,
            use_responses_api=True, output_version="responses/v1", max_retries=0,
        )
        graph = create_agent(
            model, [], middleware=[CollaborationSamplingMiddleware(repository, turn)],
            checkpointer=InMemorySaver(),
        )
        config = {"configurable": {"thread_id": str(child.thread_id)}}
        with pytest.raises(ProviderStreamFailed, match="responses_failed"):
            await graph.ainvoke({"messages": [HumanMessage("Start")]}, config=config, durability="sync")
        snapshot = await graph.aget_state(config)
    assert [message.text for message in snapshot.values["messages"]] == ["Start", "Saved before failure"]
    assert await repository.has_pending(turn)


async def test_parseable_tool_arguments_without_completed_item_are_never_dispatched(tmp_path):
    repository = TaskRepository(InMemoryStore(), coordination_path=tmp_path / "journal")
    await repository.initialize_coordination()
    root = await repository.register_team(uuid4(), uuid4(), 1)
    turn = await repository.reserve_turn(root, uuid4())
    executed = []

    @tool
    async def capture(value: str):
        """Record a sample value."""
        executed.append(value)
        return "Recorded"

    def provider(request):
        payload = response("resp_fragment", call("fc_fragment", "call_fragment", "never"))
        wire = response_for_request(request, payload)
        body = b"\n\n".join(
            event for event in wire.content.split(b"\n\n")
            if not event.startswith(b"event: response.output_item.done")
        )
        return httpx.Response(200, content=body, headers={"Content-Type": "text/event-stream"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
        model = ChatOpenAI(
            model="gpt-6-luna", api_key="fixture-only", http_async_client=client,
            use_responses_api=True, output_version="responses/v1", max_retries=0,
        )
        graph = create_agent(model, [capture], middleware=[CollaborationSamplingMiddleware(repository, turn)])
        result = await graph.ainvoke({"messages": [HumanMessage("Start")]})
    assert executed == []
    assert result["messages"][-1].tool_calls == []


@pytest.mark.parametrize("question", [False, True])
async def test_root_steer_confirmed_during_final_settlement_reopens_the_same_turn(tmp_path, question):
    repository = TaskRepository(InMemoryStore(), coordination_path=tmp_path / "journal")
    await repository.initialize_coordination()
    root = await repository.register_team(uuid4(), uuid4(), 1)
    turn = await repository.reserve_turn(root, uuid4())
    requests = []
    message_id = uuid4()

    class FinalSettlement(httpx.AsyncByteStream):
        def __init__(self, content):
            self.events = content.split(b"\n\n")

        async def __aiter__(self):
            for event in self.events:
                if event.startswith(b"event: response.completed"):
                    if question:
                        import json

                        request_id = uuid4()
                        body = json.dumps({"messageId": str(message_id), "history": {
                            "requestId": str(request_id), "status": "answered",
                            "answers": [{"question": "What now?", "answer": "Replace final"}],
                        }})
                        first = await repository.enqueue_user_input_reply(root, turn, request_id, body)
                        duplicate = await repository.enqueue_user_input_reply(root, turn, request_id, body)
                        assert first.sequence == duplicate.sequence
                        with pytest.raises(Exception, match="steerMessageConflict"):
                            await repository.enqueue_user_input_reply(root, turn, request_id, body + " ")
                    else:
                        await repository.enqueue_steer(root, turn, message_id, "Replace final")
                if event:
                    yield event + b"\n\n"

    def provider(request):
        requests.append(request.content)
        if len(requests) == 1:
            payload = response("resp_orig", text("msg_orig", "final_answer", "Original answer"))
            wire = response_for_request(request, payload)
            return httpx.Response(200, stream=FinalSettlement(wire.content), headers=wire.headers)
        return response_for_request(request, response("resp_next", text("msg_next", "final_answer", "Updated answer")))

    async with httpx.AsyncClient(transport=httpx.MockTransport(provider)) as client:
        model = ChatOpenAI(
            model="gpt-6-luna", api_key="fixture-only", http_async_client=client,
            use_responses_api=True, output_version="responses/v1", max_retries=0,
        )
        graph = create_agent(model, [], middleware=[CollaborationSamplingMiddleware(repository, turn)])
        result = await graph.ainvoke({"messages": [HumanMessage("Start")]})
    assert len(requests) == 2 and b"Replace final" in requests[1]
    assert await repository.active_turn(root) == turn
    assert [message.text for message in result["messages"]] == [
        "Start", "Original answer", "What now?\nReplace final" if question else "Replace final", "Updated answer",
    ]
