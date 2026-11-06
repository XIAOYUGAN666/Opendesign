"""T22 production App boundary; deterministic official server fixture follows below."""

import os
from uuid import uuid4

import httpx
import pytest


@pytest.mark.asyncio
async def test_end_rejects_stale_or_partial_interrupt_group(monkeypatch):
    from app.control_api.app import app

    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:2024")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "ui-test-token")
    monkeypatch.setenv("AGENT_SERVER_RUNTIME_TOKEN", "runtime-test-token")
    thread = str(uuid4())
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://127.0.0.1:2024"
    ) as client:
        result = await client.post(
            f"/plugin-runtime/threads/{thread}/end",
            headers={"authorization": "Bearer ui-test-token"},
            json={
                "threadId": str(uuid4()),
                "checkpointId": "stale",
                "interruptIds": ["partial"],
                "requestId": str(uuid4()),
            },
        )
    assert result.status_code == 422


_FIXTURE = r"""
import os
import json
import asyncio
from uuid import UUID, uuid4
from typing import Annotated
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.types import interrupt
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.runtime import Runtime
from app.agent.params.middleware.approval.gate import ExecutionAttemptRepository
from app.agent.params.middleware.approval.normalizer import ActionNormalizer
from app.agent.params.middleware.approval.grants import ThreadApprovalGrant, ExactActionGrantDescriptor
from starlette.routing import Route
from starlette.responses import JSONResponse
from app.control_api.app import app
import app.security.auth as security
from app.agent.run_context import EffectiveRunContext
from app.agent.params.middleware.approval.types import ActionIdentity
from tests.agent.test_approval_resume_boundary import payload
from app.workspaces.api_client import RuntimeBinding
from app.agent.plugin_runtime.run_scope import resolve_logical_scope, settle_existing_scopes
from app.agent.plugin_runtime.composition import get_plugin_runtime_composition
from app.agent.approval_state import ApprovalStateClient
from app.security.approval_resume import get_approval_resume_coordinator
fail_first = set()
original_update = ApprovalStateClient.update_for_end
async def fail_after_receipts(self, thread, checkpoint, patch, as_node):
    if patch is not None:
        coordinator = get_approval_resume_coordinator()
        expected = {'values':patch,'checkpoint_id':checkpoint,'as_node':as_node}
        before = await self._get_state(thread)
        async with self._client() as client:
            for target, values, check, node in [(str(thread),{'messages':[]},checkpoint,as_node), (str(uuid4()),patch,checkpoint,as_node), (str(thread),patch,'stale-checkpoint',as_node), (str(thread),patch,checkpoint,END)]:
                ticket = coordinator.issue_end_write(thread, expected)
                try:
                    await client.threads.update_state(target, values, checkpoint_id=check, as_node=node, headers={'x-task-end-intent':ticket})
                except Exception as error:
                    assert error.response.status_code == 403
                else:
                    raise AssertionError('forged exact intent was accepted')
                # A consumed invalid nonce cannot authorize even the expected patch.
                try:
                    await client.threads.update_state(str(thread), patch, checkpoint_id=checkpoint, as_node=as_node, headers={'x-task-end-intent':ticket})
                except Exception as error:
                    assert error.response.status_code == 403
                else:
                    raise AssertionError('consumed intent was replayed')
                finally:
                    coordinator.discard_end_write(ticket)
        assert await self._get_state(thread) == before
    result = await original_update(self, thread, checkpoint, patch, as_node)
    if str(thread) in fail_first and patch is not None:
        fail_first.remove(str(thread))
        raise TimeoutError('lost readback')
    return result
ApprovalStateClient.update_for_end = fail_after_receipts
async def inject(request):
    fail_first.add(request.path_params['thread'])
    return JSONResponse({})
app.router.routes.append(Route('/test/fail-after-first/{thread}', inject, methods=['POST']))
os.environ['AGENT_SERVER_RUNTIME_TOKEN'] = os.environ['PHASE0_INTERNAL_TOKEN']
owner = json.loads(os.environ.get('T22_TEST_OWNER', '{}'))
os.environ['API_SERVER_URL'] = owner.get('apiUrl', os.environ['PHASE0_AGENT_SERVER_URL'])
os.environ['API_SERVER_AGENT_TOKEN'] = owner.get('agentToken', 'isolated-api-token')
os.environ['E2B_API_KEY'] = 'isolated-invalid-not-an-e2b-key'
async def binding(workspace_id, version):
    return RuntimeBinding(workspace_id, version, 'active', 'available', 1)
if not owner:
    security.get_runtime_binding = binding
else:
    security.uuid4 = lambda: UUID(owner['logicalRunId'] if owner.get('emptyTask') else owner['draftReference']['logicalRunId'])
async def scope_observation(request):
    await settle_existing_scopes()
    return JSONResponse({'references':list(get_plugin_runtime_composition().logical_scopes)})
app.router.routes.append(Route('/test/scopes', scope_observation))
async def unresolved(request): return JSONResponse([])
app.router.routes.append(Route('/api/internal/v1/workspace-run-leases/unresolved', unresolved))
cleanup_complete = False
async def abandon_draft(request):
    value = await request.json()
    return JSONResponse({'schemaVersion':1,'taskId':request.path_params['task'],'logicalRunId':value['logicalRunId'],'interruptId':value['interruptId'],'overlayVersion':value['expectedOverlayVersion'],'state':'abandoned','cleanupComplete':cleanup_complete})
async def allow_cleanup(request):
    global cleanup_complete
    cleanup_complete = True
    return JSONResponse({})
app.router.routes.append(Route('/api/internal/v1/workspace-tasks/{task}/drafts/abandon', abandon_draft, methods=['POST']))
app.router.routes.append(Route('/test/allow-cleanup', allow_cleanup, methods=['POST']))
class State(TypedDict):
    messages: Annotated[list, add_messages]
    effective_run_context: dict
    pending_permission_actions: list
    execution_permits: list
    thread_approval_grants: list
    workspace_draft: dict
    permission_evaluations: list
    test_mode: str
async def seed(state, config, runtime: Runtime):
    mode = state['messages'][-1].content
    thread = UUID(config['configurable']['thread_id'])
    scope = resolve_logical_scope(config['configurable']['plugin_scope_ref'], thread)
    reference = owner.get('draftReference')
    if not owner and state['messages'][-1].content == 'owner-false':
        reference = {'schemaVersion':1,'taskId':str(uuid4()),'logicalRunId':str(scope.logical_run_id),'interruptId':'draft-owner-false','overlayVersion':1}
    effective = EffectiveRunContext(web_access_enabled=False, thread_id=thread, logical_run_id=scope.logical_run_id, workspace_id=UUID(owner.get('workspaceId', '11111111-1111-4111-8111-111111111111')), workspace_binding_version=1, permission_profile='ask_user', permission_profile_revision=1, reviewer_route='human', plugin_scope_ref=scope.reference, workspace_task_id=UUID(reference['taskId']) if reference else UUID(owner['taskId']) if owner.get('emptyTask') else None, workspace_overlay_version=reference['overlayVersion'] if reference else 0 if owner.get('emptyTask') else None, workspace_run_lease_id=UUID(owner['leaseId']) if owner.get('emptyTask') else None)
    calls = [{'id':'call-1','name':'execute','args':{'command':'echo end-test'}}]
    if mode in {'mixed', 'mixed-completed', 'pending-result', 'resume-factory-error-mixed'}:
        calls.append({'id':'call-2','name':'read_file','args':{'file_path':'/workspace/readme.md'}})
    evaluations = []
    for call in calls:
        action = ActionNormalizer().normalize(call)
        identity = ActionIdentity(str(effective.logical_run_id), str(thread), call['id'], str(effective.workspace_id), 1, 1, action.normalized_action_hash)
        evaluations.append({'toolCallId':call['id'],'identity':identity.storage_value(),'action':action.storage_value(),'route':'human' if call['id']=='call-1' else 'allow'})
    identity = ActionIdentity.from_storage(evaluations[0]['identity'])
    prior = ActionIdentity(str(uuid4()), str(thread), 'call-1', str(effective.workspace_id), 1, 1, identity.normalized_action_hash)
    repository = ExecutionAttemptRepository(runtime.store)
    claimed = await repository.claim(identity=prior, permit_id=uuid4())
    await repository.complete(identity=prior, attempt=claimed, result_status='succeeded')
    grant = ThreadApprovalGrant(uuid4(), 'prior-interrupt', ExactActionGrantDescriptor(normalized_action_hash=identity.normalized_action_hash), thread, effective.workspace_id, 1, 1, 1)
    if state['messages'][-1].content == 'unknown':
        await ExecutionAttemptRepository(runtime.store).claim(identity=identity, permit_id=uuid4())
    history = [AIMessage(id=str(uuid4()), content='', tool_calls=[calls[0]]), ToolMessage(id=str(uuid4()), content='prior-completed', tool_call_id='call-1', status='success'), AIMessage(id=str(uuid4()), content='', tool_calls=calls)]
    if mode in {'mixed-completed', 'resume-factory-error-mixed'}:
        completed = ActionIdentity.from_storage(evaluations[1]['identity'])
        attempt = await repository.claim(identity=completed, permit_id=uuid4())
        await repository.complete(identity=completed, attempt=attempt, result_status='succeeded')
        history.append(ToolMessage(id=str(uuid4()), content='current-completed', tool_call_id='call-2', status='success'))
    return {'effective_run_context': effective.storage_value(), 'workspace_draft':reference, 'pending_permission_actions': [evaluations[0]], 'permission_evaluations':evaluations, 'execution_permits': [], 'thread_approval_grants': [grant.storage_value()], 'messages': history, 'test_mode':mode}
async def race_observation(request):
    state = getattr(app.state, 'race_state', {})
    if request.method == 'POST':
        state['release'] = True
    return JSONResponse(state)
app.router.routes.append(Route('/test/race', race_observation, methods=['GET', 'POST']))
async def pause(state, config, runtime: Runtime):
    if state['messages'][0].content == 'running':
        await asyncio.sleep(60)
    public = payload().model_dump(mode='json')
    public['action_requests'][0]['args']['action_hash'] = state['pending_permission_actions'][0]['identity']['normalizedActionHash']
    interrupt(public)
    if state['test_mode'] == 'race-respond':
        app.state.race_state = {'entered':True, 'release':False, 'dispatches':0}
        while not app.state.race_state['release']:
            await asyncio.sleep(.01)
        identity = ActionIdentity.from_storage(state['permission_evaluations'][0]['identity'])
        repository = ExecutionAttemptRepository(runtime.store)
        attempt = await repository.claim(identity=identity, permit_id=uuid4())
        app.state.race_state['dispatches'] += 1
        await repository.complete(identity=identity, attempt=attempt, result_status='succeeded')
        return {'messages':[ToolMessage(id=str(uuid4()), content='zero-side-effect completed', tool_call_id='call-1', status='success')], 'pending_permission_actions':[], 'execution_permits':[]}
    return {}
async def completed_sibling(state, runtime: Runtime):
    repository = ExecutionAttemptRepository(runtime.store)
    completed = ActionIdentity.from_storage(state['permission_evaluations'][1]['identity'])
    attempt = await repository.claim(identity=completed, permit_id=uuid4())
    await repository.complete(identity=completed, attempt=attempt, result_status='succeeded')
    return {'messages':[ToolMessage(id=str(uuid4()), content='current-completed', tool_call_id='call-2', status='success')]}
builder = StateGraph(State)
builder.add_node('seed', seed)
builder.add_node('pause', pause)
builder.add_node('sibling', completed_sibling)
builder.add_edge(START, 'seed')
builder.add_conditional_edges('seed', lambda state:['pause','sibling'] if state['test_mode']=='pending-result' else ['pause'])
builder.add_edge('pause', END)
builder.add_edge('sibling', END)
compiled_agent = builder.compile()
async def fail_factory(request):
    app.state.factory_failures = {request.path_params['thread']}
    return JSONResponse({})
app.router.routes.append(Route('/test/fail-factory/{thread}', fail_factory, methods=['POST']))
from contextlib import asynccontextmanager
from langgraph_sdk.runtime import ServerRuntime
from langchain_core.runnables import RunnableConfig
@asynccontextmanager
async def agent(config: RunnableConfig, runtime: ServerRuntime):
    if runtime.execution_runtime is not None and str(config['configurable']['thread_id']) in getattr(app.state, 'factory_failures', set()):
        raise RuntimeError('controlled pre-dispatch factory failure')
    yield compiled_agent
auth = security.auth
"""


@pytest.mark.parametrize(
    "mode",
    [
        "normal",
        "lost-readback",
        "unknown",
        "mixed",
        "mixed-completed",
        "pending-result",
        "owner-false",
        "race-respond",
        "race-end",
        "resume-factory-error",
        "resume-factory-error-mixed",
    ],
)
def test_real_sdk_end_pairs_receipt_and_clears_graph_without_widening_auth(
    tmp_path, mode
):
    import asyncio
    import json
    from pathlib import Path

    from langchain_core.messages import convert_to_messages
    from langgraph_sdk import get_client
    from tests.support.agent_server_process import running_agent_server

    root = Path(__file__).resolve().parents[2]
    fixture = tmp_path / "application"
    fixture.mkdir()
    (fixture / "fixture.py").write_text(
        "import sys\nsys.path.insert(0, " + repr(str(root)) + ")\n" + _FIXTURE,
        encoding="utf-8",
    )
    (fixture / "langgraph.json").write_text(
        json.dumps(
            {
                "dependencies": ["."],
                "graphs": {"agent": "./fixture.py:agent"},
                "auth": {"path": "./fixture.py:auth"},
                "http": {"app": "./fixture.py:app"},
                "env": {},
            }
        )
    )
    with running_agent_server(
        fixture,
        workspace_root=root,
        extra_env={
            "E2B_API_KEY": "",
            "LANGSMITH_API_KEY": "",
            "AGENT_SERVER_STATE_DIR": str(fixture / "state"),
        },
    ) as server:

        async def exercise():
            headers = {"authorization": "Bearer " + server.ui_token}
            async with (
                get_client(url=server.url, headers=headers) as client,
                get_client(
                    url=server.url,
                    headers={"authorization": "Bearer " + server.internal_token},
                ) as runtime,
                httpx.AsyncClient(
                    base_url=server.url, headers=headers, timeout=30
                ) as http,
            ):
                host = await http.put(
                    "/plugin-runtime/host-snapshot",
                    json={
                        "schemaVersion": 2,
                        "hostGeneration": str(uuid4()),
                        "revision": 1,
                        "leaseTtlSeconds": 30,
                        "connectors": [],
                        "installations": [],
                        "executionObservations": [],
                    },
                    headers={"authorization": "Bearer " + server.internal_token},
                )
                assert host.status_code == 200, host.text
                thread = await client.threads.create(
                    metadata={
                        "graph_id": "agent",
                        "workspace_id": "11111111-1111-4111-8111-111111111111",
                        "workspace_binding_version": 1,
                    }
                )
                thread_id = thread["thread_id"]
                run = await client.runs.create(
                    thread_id,
                    "agent",
                    input={"messages": [{"role": "user", "content": mode}]},
                )
                await client.runs.join(thread_id, run["run_id"])
                current = await client.threads.get_state(thread_id)
                assert current["tasks"], current
                before_attempts = await runtime.store.search_items(
                    ("approval", "execution-attempts", thread_id), limit=100, offset=0
                )
                assert any(
                    item["value"]["state"] == "completed"
                    for item in before_attempts["items"]
                )
                if mode == "pending-result":
                    results = [
                        message
                        for task in current["tasks"]
                        if isinstance(task.get("result"), dict)
                        for message in task["result"].get("messages", [])
                    ]
                    assert (
                        len(results) == 1
                        and results[0]["tool_call_id"] == "call-2"
                        and results[0]["status"] == "success"
                    )
                    assert results[0] in current["values"]["messages"]
                # A completed physical Run can still hold real HITL interrupts.
                stopped = await http.post(
                    f"/threads/{thread_id}/runs/{run['run_id']}/cancel?action=interrupt&wait=1"
                )
                assert stopped.status_code == 404
                assert (await client.threads.get_state(thread_id)) == current
                for token in [server.ui_token, server.internal_token]:
                    denied = await http.post(
                        "/threads",
                        json={
                            "metadata": {
                                "graph_id": "agent",
                                "workspace_id": "11111111-1111-4111-8111-111111111111",
                                "workspace_binding_version": 1,
                            },
                            "supersteps": [[{"values": {"messages": []}}]],
                        },
                        headers={"authorization": "Bearer " + token},
                    )
                    assert denied.status_code == 403
                assert (
                    await http.post(
                        "/threads/search",
                        json={},
                        headers={"authorization": "Bearer " + server.internal_token},
                    )
                ).status_code == 403
                intent = {
                    "threadId": thread_id,
                    "checkpointId": current["checkpoint"]["checkpoint_id"],
                    "interruptIds": [
                        item["id"]
                        for task in current["tasks"]
                        for item in task.get("interrupts", [])
                    ],
                    "requestId": str(uuid4()),
                }
                read_path = f"/plugin-runtime/threads/{thread_id}/end"
                absent = await http.get(read_path)
                assert absent.status_code == 200, absent.text
                assert absent.json() == {
                    "threadId": thread_id, "result": None, "continuation": None
                }
                wrong_role = await http.get(
                    read_path,
                    headers={"authorization": "Bearer " + server.internal_token},
                )
                assert wrong_role.status_code == 403
                respond = {
                    "assistant_id": "agent",
                    "command": {
                        "resume": {
                            key: {
                                "decisions": [{"type": "approve"}],
                                "grant_requests": [],
                            }
                            for key in intent["interruptIds"]
                        }
                    },
                    "durability": "sync",
                }
                if mode.startswith("resume-factory-error"):
                    await http.post(f"/test/fail-factory/{thread_id}")
                    accepted = await http.post(
                        f"/threads/{thread_id}/commands",
                        json={"id":37, "method":"input.respond", "params":{
                            "namespace":[], "interrupt_id":intent["interruptIds"][0],
                            "response":{"decisions":[{"type":"approve"}]},
                        }},
                    )
                    assert accepted.status_code == 200, accepted.text
                    assert accepted.json()["id"] == 37
                    for _ in range(200):
                        runs = await client.runs.list(thread_id, limit=10)
                        failed = [r for r in runs if r["run_id"] != run["run_id"]]
                        if failed and failed[0]["status"] == "error":
                            break
                        await asyncio.sleep(.05)
                    else:
                        pytest.fail(f"controlled physical resume did not fail: {failed}")
                    assert (await client.threads.get_state(thread_id)) == current
                    ended = await http.post(read_path, json=intent)
                    assert ended.status_code == 200, ended.text
                    assert ended.json()["status"] == "ended", ended.text
                    final = await client.threads.get_state(thread_id)
                    assert final["next"] == [] and final["tasks"] == []
                    receipts = [m for m in final["values"]["messages"] if m["type"] == "tool"]
                    expected_results = ["prior-completed"]
                    if mode.endswith("-mixed"):
                        expected_results.append("current-completed")
                    assert [m["content"] for m in receipts] == [*expected_results, "User abandoned; not executed"]
                    after_attempts = await runtime.store.search_items(
                        ("approval", "execution-attempts", thread_id), limit=100, offset=0
                    )
                    assert after_attempts == before_attempts
                    rejected = await http.post(f"/threads/{thread_id}/runs", json=respond)
                    assert rejected.status_code == 409, rejected.text
                    assert (await http.get("/test/scopes")).json()["references"] == []
                    return
                if mode == "race-respond":
                    accepted = await http.post(
                        f"/threads/{thread_id}/runs", json=respond
                    )
                    assert accepted.status_code == 200, accepted.text
                    for _ in range(500):
                        if (await http.get("/test/race")).json().get("entered"):
                            break
                        await asyncio.sleep(0.01)
                    else:
                        pytest.fail(
                            "accepted resume never reached controlled running node"
                        )
                    rejected = await http.post(
                        f"/plugin-runtime/threads/{thread_id}/end", json=intent
                    )
                    assert rejected.status_code == 409, rejected.text
                    await http.post("/test/race")
                    await client.runs.join(thread_id, accepted.json()["run_id"])
                    final = await client.threads.get_state(thread_id)
                    assert final["next"] == [] and final["tasks"] == []
                    assert (await http.get("/test/race")).json()["dispatches"] == 1
                    assert [
                        m["content"]
                        for m in final["values"]["messages"]
                        if m["type"] == "tool"
                    ] == ["prior-completed", "zero-side-effect completed"]
                    assert (await http.get("/test/scopes")).json()["references"] == []
                    # No end intent can block the normally completed scope or next input.
                    next_run = await client.runs.create(
                        thread_id,
                        "agent",
                        input={"messages": [{"role": "user", "content": "normal"}]},
                    )
                    await client.runs.join(thread_id, next_run["run_id"])
                    return
                partial = await http.post(
                    f"/plugin-runtime/threads/{thread_id}/end",
                    json={**intent, "checkpointId": "stale"},
                )
                assert partial.status_code == 409, partial.text
                for token in [server.ui_token, server.internal_token]:
                    denied = await http.post(
                        f"/threads/{thread_id}/state",
                        json={"values": {"messages": []}},
                        headers={"authorization": "Bearer " + token},
                    )
                    assert denied.status_code == 403, denied.text
                if mode == "lost-readback":
                    await http.post(f"/test/fail-after-first/{thread_id}")
                    initial = await http.post(
                        f"/plugin-runtime/threads/{thread_id}/end", json=intent
                    )
                    assert initial.json()["status"] == "ending"
                    accepted = await http.get(read_path)
                    assert accepted.status_code == 200, accepted.text
                    assert accepted.json()["continuation"] == intent
                    assert accepted.json()["result"] == initial.json()
                    blocked = await http.post(
                        f"/threads/{thread_id}/runs",
                        json={"assistant_id": "agent", "input": {"messages": []}},
                    )
                    assert blocked.status_code == 409
                    references = await http.get("/test/scopes")
                    assert references.json()["references"] == [
                        current["values"]["effective_run_context"]["pluginScopeRef"]
                    ]
                result = await http.post(
                    f"/plugin-runtime/threads/{thread_id}/end", json=intent
                )
                assert result.status_code == 200, result.text
                if mode == "owner-false":
                    assert result.json()["status"] == "ending"
                    stopped = await client.threads.get_state(thread_id)
                    assert stopped["next"] == [] and stopped["tasks"] == []
                    # After END removed interrupts, navigation can recover only
                    # the same accepted owner intent; the read never resumes it.
                    recovered = await http.get(read_path)
                    assert recovered.status_code == 200, recovered.text
                    assert recovered.json()["continuation"] == intent
                    assert recovered.json()["result"] == result.json()
                    assert (await client.threads.get_state(thread_id)) == stopped
                    assert (await http.get("/test/scopes")).json()["references"] == [
                        current["values"]["effective_run_context"]["pluginScopeRef"]
                    ]
                    assert (
                        await http.post(
                            f"/threads/{thread_id}/runs",
                            json={"assistant_id": "agent", "input": {"messages": []}},
                        )
                    ).status_code == 409
                    again = await http.post(
                        f"/plugin-runtime/threads/{thread_id}/end", json=intent
                    )
                    assert again.json()["status"] == "ending"
                    await http.post("/test/allow-cleanup")
                    result = await http.post(
                        read_path, json=recovered.json()["continuation"]
                    )
                    assert (await client.threads.get_state(thread_id)) == stopped
                if mode == "unknown":
                    assert result.json()["status"] == "externalResultUnknown"
                    unknown = await http.get(read_path)
                    assert unknown.status_code == 200, unknown.text
                    assert unknown.json()["result"] == result.json()
                    assert unknown.json()["continuation"] is None
                    final = await client.threads.get_state(thread_id)
                    assert final["next"] == [] and final["tasks"] == []
                    assert (
                        final["values"]["thread_approval_grants"]
                        == current["values"]["thread_approval_grants"]
                    )
                    assert [
                        m for m in final["values"]["messages"] if m["type"] == "tool"
                    ] == [
                        m for m in current["values"]["messages"] if m["type"] == "tool"
                    ]
                    assert (
                        await http.post(
                            f"/threads/{thread_id}/runs",
                            json={"assistant_id": "agent", "input": {"messages": []}},
                        )
                    ).status_code == 409
                    assert (
                        await runtime.store.search_items(
                            ("approval", "execution-attempts", thread_id),
                            limit=100,
                            offset=0,
                        )
                    ) == before_attempts
                    assert (await http.get("/test/scopes")).json()["references"] == [
                        current["values"]["effective_run_context"]["pluginScopeRef"]
                    ]
                    return
                assert result.json()["status"] == "ended", result.text
                ended = await http.get(read_path)
                assert ended.status_code == 200, ended.text
                assert ended.json()["result"] == result.json()
                assert ended.json()["continuation"] is None
                if mode == "race-end":
                    rejected = await http.post(
                        f"/threads/{thread_id}/runs", json=respond
                    )
                    assert rejected.status_code == 409, rejected.text
                    assert (await http.get("/test/race")).json().get(
                        "dispatches", 0
                    ) == 0
                final = await client.threads.get_state(thread_id)
                assert final["next"] == [] and final["tasks"] == []
                receipts = [
                    m for m in final["values"]["messages"] if m["type"] == "tool"
                ]
                assert len(receipts) == (
                    3 if mode in {"mixed", "mixed-completed", "pending-result"} else 2
                )
                assert {
                    m["tool_call_id"] for m in receipts if m["status"] == "error"
                } == ({"call-1", "call-2"} if mode == "mixed" else {"call-1"})
                canonical = lambda messages: [
                    message.model_dump(mode="json")
                    for message in convert_to_messages(messages)
                ]
                assert all(
                    message in canonical(final["values"]["messages"])
                    for message in canonical(current["values"]["messages"])
                )
                assert (
                    final["values"]["thread_approval_grants"]
                    == current["values"]["thread_approval_grants"]
                )
                assert receipts[0]["content"] == "prior-completed"
                repeat = await http.post(
                    f"/plugin-runtime/threads/{thread_id}/end", json=intent
                )
                assert repeat.json()["status"] == "ended"
                assert (await client.threads.get_state(thread_id)) == final
                assert (
                    await runtime.store.search_items(
                        ("approval", "execution-attempts", thread_id),
                        limit=100,
                        offset=0,
                    )
                ) == before_attempts
                assert (await http.get("/test/scopes")).json()["references"] == []
                if mode == "normal":
                    second = await client.runs.create(
                        thread_id,
                        "agent",
                        input={"messages": [{"role": "user", "content": "normal"}]},
                    )
                    await client.runs.join(thread_id, second["run_id"])
                    later = await client.threads.get_state(thread_id)
                    assert (
                        later["values"]["effective_run_context"]["logicalRunId"]
                        != current["values"]["effective_run_context"]["logicalRunId"]
                    )
                    old_retry = await http.post(
                        f"/plugin-runtime/threads/{thread_id}/end", json=intent
                    )
                    assert old_retry.json()["status"] == "ended"
                    assert (await client.threads.get_state(thread_id)) == later
                    next_intent = {
                        "threadId": thread_id,
                        "checkpointId": later["checkpoint"]["checkpoint_id"],
                        "interruptIds": [
                            item["id"]
                            for task in later["tasks"]
                            for item in task.get("interrupts", [])
                        ],
                        "requestId": str(uuid4()),
                    }
                    assert (
                        await http.post(
                            f"/plugin-runtime/threads/{thread_id}/end", json=next_intent
                        )
                    ).json()["status"] == "ended"
                    newest = await client.threads.get_state(thread_id)
                    assert all(
                        message in canonical(newest["values"]["messages"])
                        for message in canonical(final["values"]["messages"])
                    )
                    cancellations = [
                        m
                        for m in newest["values"]["messages"]
                        if m["type"] == "tool" and m["status"] == "error"
                    ]
                    assert (
                        len(cancellations) == 2
                        and len({m["id"] for m in cancellations}) == 2
                    )

        asyncio.run(exercise())


def test_running_stop_uses_official_interrupt_cancel_and_keeps_state_writes_closed(
    tmp_path,
):
    import asyncio
    import json
    from pathlib import Path

    from langgraph_sdk import get_client
    from tests.support.agent_server_process import running_agent_server

    root = Path(__file__).resolve().parents[2]
    fixture = tmp_path / "application"
    fixture.mkdir()
    (fixture / "fixture.py").write_text(
        "import sys\nsys.path.insert(0, " + repr(str(root)) + ")\n" + _FIXTURE,
        encoding="utf-8",
    )
    (fixture / "langgraph.json").write_text(
        json.dumps(
            {
                "dependencies": ["."],
                "graphs": {"agent": "./fixture.py:agent"},
                "auth": {"path": "./fixture.py:auth"},
                "http": {"app": "./fixture.py:app"},
                "env": {},
            }
        )
    )
    with running_agent_server(
        fixture,
        workspace_root=root,
        extra_env={
            "E2B_API_KEY": "",
            "LANGSMITH_API_KEY": "",
            "AGENT_SERVER_STATE_DIR": str(fixture / "state"),
        },
    ) as server:

        async def exercise():
            ui = {"authorization": "Bearer " + server.ui_token}
            async with (
                get_client(url=server.url, headers=ui) as client,
                httpx.AsyncClient(base_url=server.url, headers=ui, timeout=30) as http,
            ):
                host = await http.put(
                    "/plugin-runtime/host-snapshot",
                    json={
                        "schemaVersion": 2,
                        "hostGeneration": str(uuid4()),
                        "revision": 1,
                        "leaseTtlSeconds": 30,
                        "connectors": [],
                        "installations": [],
                        "executionObservations": [],
                    },
                    headers={"authorization": "Bearer " + server.internal_token},
                )
                assert host.status_code == 200
                thread = (
                    await client.threads.create(
                        metadata={
                            "graph_id": "agent",
                            "workspace_id": "11111111-1111-4111-8111-111111111111",
                            "workspace_binding_version": 1,
                        }
                    )
                )["thread_id"]
                run = await client.runs.create(
                    thread,
                    "agent",
                    input={"messages": [{"role": "user", "content": "running"}]},
                )
                for _ in range(100):
                    current = await client.threads.get_state(thread)
                    if current.get("values", {}).get(
                        "effective_run_context"
                    ) and current.get("next") == ["pause"]:
                        break
                    await asyncio.sleep(0.05)
                else:
                    raise AssertionError(
                        "Running graph did not reach the isolated wait node"
                    )
                path = f"/threads/{thread}/runs/{run['run_id']}/cancel"
                before = await client.threads.get_state(thread)
                await client.runs.cancel(
                    thread, run["run_id"], wait=True, action="interrupt"
                )
                assert (await client.runs.get(thread, run["run_id"]))[
                    "status"
                ] == "interrupted"
                for query in [
                    "?action=rollback",
                    "?action=unknown",
                    "?action=interrupt&action=interrupt",
                    "?wait=1&wait=0",
                    "?extra=x",
                ]:
                    assert (await http.post(path + query)).status_code in {403, 422}
                assert (
                    await http.post(
                        path,
                        headers={"authorization": "Bearer " + server.internal_token},
                    )
                ).status_code == 403
                assert (
                    await http.post(
                        f"/threads/{thread}/state",
                        json={"values": {"messages": []}},
                        headers={"x-task-end-intent": "forged"},
                    )
                ).status_code == 403
                assert (
                    await http.patch(
                        f"/threads/{thread}",
                        json={"metadata": {"title": "still editable"}},
                    )
                ).status_code == 200
                assert (await client.threads.get_state(thread))["values"][
                    "messages"
                ] == before["values"]["messages"]
                assert (
                    await http.post(path, json={"action": "interrupt"})
                ).status_code == 403
                other = (
                    await client.threads.create(
                        metadata={
                            "graph_id": "agent",
                            "workspace_id": "11111111-1111-4111-8111-111111111111",
                            "workspace_binding_version": 1,
                        }
                    )
                )["thread_id"]
                assert (
                    await http.post(
                        f"/threads/{other}/runs/{run['run_id']}/cancel?action=interrupt&wait=1"
                    )
                ).status_code == 404

        asyncio.run(exercise())


@pytest.mark.skipif(
    os.environ.get("T22_RUN_REAL_API_OWNER") != "1",
    reason="Explicit disposable PostgreSQL/API child integration",
)
@pytest.mark.parametrize("owner_mode", ["draft", "empty-task"])
def test_workspace_draft_is_settled_by_its_owner(tmp_path, owner_mode):
    import asyncio
    import json
    import subprocess
    import time
    from pathlib import Path

    from langgraph_sdk import get_client
    from tests.support.agent_server_process import running_agent_server

    root = Path(__file__).resolve().parents[2]
    api_root = root.parent / "api-server"
    thread_id, logical = str(uuid4()), str(uuid4())
    ready_file = tmp_path / "api-ready.json"
    child = subprocess.Popen(
        [
            str(api_root / ".venv/Scripts/python.exe"),
            "-B",
            "-m",
            "tests.support.plugin_task_end_server",
            "--ready-file",
            str(ready_file),
            "--thread-id",
            thread_id,
            "--logical-run-id",
            logical,
            "--interrupt-id",
            "draft-owner-1",
        ],
        cwd=api_root,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 45
        ready = None
        while ready is None and time.monotonic() < deadline:
            if child.poll() is not None:
                raise AssertionError("API owner exited before readiness")
            try:
                ready = json.loads(ready_file.read_text(encoding="utf-8"))
            except (FileNotFoundError, json.JSONDecodeError):
                time.sleep(0.05)
        assert ready is not None, "API owner did not become ready"
        control = None
        control_thread_id = thread_id
        if owner_mode == "empty-task":
            control = ready
            thread_id, logical = str(uuid4()), str(uuid4())
            with httpx.Client(
                base_url=ready["apiUrl"],
                headers={"authorization": "Bearer " + ready["agentToken"]},
                timeout=15,
            ) as api:
                binding = {
                    "threadId": thread_id,
                    "workspaceBindingVersion": ready["workspaceBindingVersion"],
                }
                task = api.post(
                    f"/api/internal/v1/workspaces/{ready['workspaceId']}/workspace-tasks",
                    json=binding,
                )
                assert task.status_code == 201, task.text
                lease = api.post(
                    f"/api/internal/v1/workspaces/{ready['workspaceId']}/workspace-run-leases",
                    json={**binding, "runId": logical},
                )
                assert lease.status_code == 201, lease.text
                task_id, lease_id = task.json()["taskId"], lease.json()["leaseId"]
                refreshed = api.post(
                    f"/api/internal/v1/workspace-tasks/{task_id}/refresh",
                    json={"leaseId": lease_id},
                )
                assert refreshed.status_code == 200, refreshed.text
                interrupted = api.post(
                    f"/api/internal/v1/workspace-run-leases/{lease_id}/interrupt"
                )
                assert interrupted.status_code == 200, interrupted.text
            ready = {
                key: value for key, value in ready.items() if key != "draftReference"
            } | {
                "emptyTask": True,
                "taskId": task_id,
                "leaseId": lease_id,
                "logicalRunId": logical,
            }
        fixture = tmp_path / "application"
        fixture.mkdir()
        (fixture / "fixture.py").write_text(
            "import sys\nsys.path.insert(0, " + repr(str(root)) + ")\n" + _FIXTURE,
            encoding="utf-8",
        )
        (fixture / "langgraph.json").write_text(
            json.dumps(
                {
                    "dependencies": ["."],
                    "graphs": {"agent": "./fixture.py:agent"},
                    "auth": {"path": "./fixture.py:auth"},
                    "http": {"app": "./fixture.py:app"},
                    "env": {},
                }
            )
        )
        with running_agent_server(
            fixture,
            workspace_root=root,
            extra_env={
                "E2B_API_KEY": "",
                "LANGSMITH_API_KEY": "",
                "AGENT_SERVER_STATE_DIR": str(fixture / "state"),
                "T22_TEST_OWNER": json.dumps(ready),
            },
        ) as server:

            async def exercise():
                ui = {"authorization": "Bearer " + server.ui_token}
                async with (
                    get_client(url=server.url, headers=ui) as client,
                    httpx.AsyncClient(
                        base_url=server.url, headers=ui, timeout=30
                    ) as http,
                    httpx.AsyncClient(
                        base_url=ready["apiUrl"],
                        headers={"authorization": "Bearer " + ready["agentToken"]},
                        timeout=10,
                    ) as api,
                ):
                    host = await http.put(
                        "/plugin-runtime/host-snapshot",
                        json={
                            "schemaVersion": 2,
                            "hostGeneration": str(uuid4()),
                            "revision": 1,
                            "leaseTtlSeconds": 30,
                            "connectors": [],
                            "installations": [],
                            "executionObservations": [],
                        },
                        headers={"authorization": "Bearer " + server.internal_token},
                    )
                    assert host.status_code == 200
                    await client.threads.create(
                        thread_id=thread_id,
                        metadata={
                            "graph_id": "agent",
                            "workspace_id": ready["workspaceId"],
                            "workspace_binding_version": 1,
                        },
                    )
                    run = await client.runs.create(
                        thread_id,
                        "agent",
                        input={"messages": [{"role": "user", "content": "joint"}]},
                    )
                    await client.runs.join(thread_id, run["run_id"])
                    current = await client.threads.get_state(thread_id)
                    if owner_mode == "draft":
                        assert (
                            current["values"]["workspace_draft"]
                            == ready["draftReference"]
                        )
                    else:
                        assert current["values"]["workspace_draft"] is None
                        assert (
                            current["values"]["effective_run_context"][
                                "workspaceTaskId"
                            ]
                            == ready["taskId"]
                        )
                        assert (
                            current["values"]["effective_run_context"][
                                "workspaceOverlayVersion"
                            ]
                            == 0
                        )
                    reference = ready.get(
                        "draftReference", {"taskId": ready.get("taskId")}
                    )
                    intent = {
                        "threadId": thread_id,
                        "checkpointId": current["checkpoint"]["checkpoint_id"],
                        "interruptIds": [
                            item["id"]
                            for task in current["tasks"]
                            for item in task.get("interrupts", [])
                        ],
                        "requestId": str(uuid4()),
                    }
                    assert (
                        await api.get(
                            f"/api/internal/v1/workspace-tasks/{reference['taskId']}"
                        )
                    ).json()["overlayVersion"] == (1 if owner_mode == "draft" else 0)
                    original_leases = await api.get(
                        "/api/internal/v1/workspace-run-leases/unresolved",
                        params={
                            "workspaceId": ready["workspaceId"],
                            "threadId": thread_id,
                        },
                    )
                    assert original_leases.status_code == 200
                    assert len(original_leases.json()) == 1
                    original_lease = original_leases.json()[0]
                    assert original_lease["state"] == "interrupted"
                    lease_path = f"/api/internal/v1/workspace-run-leases/{original_lease['leaseId']}"
                    exact_lease = await api.get(lease_path)
                    assert exact_lease.status_code == 200
                    assert exact_lease.json()["runId"] == logical
                    assert exact_lease.json()["threadId"] == thread_id
                    assert exact_lease.json()["state"] == "interrupted"
                    result = await http.post(
                        f"/plugin-runtime/threads/{thread_id}/end", json=intent
                    )
                    assert (
                        result.status_code == 200 and result.json()["status"] == "ended"
                    ), result.text
                    unresolved = await api.get(
                        "/api/internal/v1/workspace-run-leases/unresolved",
                        params={
                            "workspaceId": ready["workspaceId"],
                            "threadId": thread_id,
                        },
                    )
                    assert unresolved.status_code == 200 and unresolved.json() == [], (
                        unresolved.text
                    )
                    settled_lease = await api.get(lease_path)
                    assert settled_lease.status_code == 200
                    assert settled_lease.json()["state"] == "aborted"
                    final = await client.threads.get_state(thread_id)
                    assert final["next"] == [] and final["tasks"] == []
                    assert (
                        await api.get(
                            f"/api/internal/v1/workspace-tasks/{reference['taskId']}"
                        )
                    ).json()["overlayVersion"] == (2 if owner_mode == "draft" else 0)
                    if owner_mode == "draft":
                        old = await api.get(
                            f"/api/internal/v1/workspace-tasks/{reference['taskId']}/drafts/{logical}/{reference['interruptId']}"
                        )
                        assert old.status_code == 404
                        retry = await api.post(
                            f"/api/internal/v1/workspace-tasks/{reference['taskId']}/drafts/abandon",
                            json={
                                "logicalRunId": logical,
                                "interruptId": reference["interruptId"],
                                "expectedOverlayVersion": 1,
                            },
                        )
                        assert (
                            retry.status_code == 200
                            and retry.json()["cleanupComplete"] is True
                            and retry.json()["overlayVersion"] == 1
                        )
                    else:
                        control_ref = control["draftReference"]
                        prior = await api.get(
                            f"/api/internal/v1/workspace-tasks/{control_ref['taskId']}/drafts/{control_ref['logicalRunId']}/{control_ref['interruptId']}"
                        )
                        assert prior.status_code == 200
                        assert {
                            key: value
                            for key, value in prior.json().items()
                            if key != "state"
                        } == control_ref
                        assert prior.json()["state"] == "sealed"
                        retained = await api.get(
                            "/api/internal/v1/workspace-run-leases/unresolved",
                            params={
                                "workspaceId": control["workspaceId"],
                                "threadId": control_thread_id,
                            },
                        )
                        assert (
                            len(retained.json()) == 1
                            and retained.json()[0]["state"] == "interrupted"
                        )
                    assert (await http.get("/test/scopes")).json()["references"] == []
                    if owner_mode == "empty-task":
                        repeated = await http.post(
                            f"/plugin-runtime/threads/{thread_id}/end", json=intent
                        )
                        assert repeated.json()["status"] == "ended"
                        assert (await client.threads.get_state(thread_id)) == final
                        assert (
                            await api.get(lease_path)
                        ).json() == settled_lease.json()
                        next_run = await http.post(
                            f"/threads/{thread_id}/runs",
                            json={
                                "assistant_id": "agent",
                                "input": {
                                    "messages": [{"role": "user", "content": "joint"}]
                                },
                            },
                        )
                        assert next_run.status_code == 200, next_run.text
                        await client.runs.join(thread_id, next_run.json()["run_id"])

            asyncio.run(exercise())
    finally:
        output, errors = child.communicate('{"command":"shutdown"}\n', timeout=35)
        assert child.returncode == 0, errors
        assert output == ""
        assert not ready_file.exists()
