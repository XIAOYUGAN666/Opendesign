from uuid import uuid4

import pytest
from langchain_core.messages import AIMessage
from langgraph.runtime import Runtime
from pydantic import ValidationError

from src.agent.approvals.normalizer import ActionNormalizer
from src.agent.middleware.user_input import UserInputMiddleware
from src.agent.tools.user_input import eligible_user_input_tool_names, request_user_input
from src.agent.tools.user_input_contract import (
    UserInputArgs,
    UserInputResponseV1,
    build_prompt,
    resolve_answers,
)


def test_root_exposure_depends_on_same_turn_capability():
    assert eligible_user_input_tool_names(None, can_steer=True) == set()
    assert eligible_user_input_tool_names(object(), can_steer=False) == {"request_user_input"}
    assert eligible_user_input_tool_names(object(), can_steer=True) == {
        "request_user_input",
        "request_user_input_async",
    }
    assert set(request_user_input.tool_call_schema.model_json_schema()["properties"]) == {
        "questions"
    }


@pytest.mark.asyncio
async def test_mixed_waiting_batch_emits_no_tool_dispatch():
    guard = UserInputMiddleware(None)
    message = AIMessage(
        content="",
        tool_calls=[
            {
                "name": "request_user_input",
                "args": {"questions": [{"title": "Which?"}]},
                "id": "question",
            },
            {
                "name": "write_file",
                "args": {"file_path": "fixture.txt", "content": "x"},
                "id": "write",
            },
        ],
    )
    result = await guard.aafter_model({"messages": [message]}, Runtime())
    assert result is not None
    assert result["jump_to"] == "model"
    assert [(m.tool_call_id, m.status) for m in result["messages"]] == [
        ("question", "error"),
        ("write", "error"),
    ]


def test_user_input_args_are_strict_and_bounded():
    for questions in (
        [],
        [{"title": " "}],
        [{"title": "x"}] * 4,
        [{"title": "x", "options": ["a", "b", "c", "d"]}],
    ):
        with pytest.raises(ValidationError):
            UserInputArgs.model_validate({"questions": questions})
    with pytest.raises(ValidationError):
        UserInputArgs.model_validate({"questions": [{"title": "x"}], "threadId": str(uuid4())})


def test_answer_uses_only_the_server_question_and_choice():
    args = UserInputArgs.model_validate({"questions": [{"title": "Which?", "options": ["A", "B"]}]})
    thread_id, logical_run_id = uuid4(), uuid4()
    prompt = build_prompt(
        args,
        thread_id=thread_id,
        logical_run_id=logical_run_id,
        tool_call_id="call-1",
        mode="blocking",
    )
    question = prompt.questions[0]
    body = {
        "requestId": prompt.requestId,
        "messageId": uuid4(),
        "result": {
            "kind": "answered",
            "answers": [
                {
                    "questionId": question.questionId,
                    "kind": "option",
                    "optionId": question.options[1].optionId,
                }
            ],
        },
    }
    response = UserInputResponseV1.model_validate(body)
    assert resolve_answers(prompt, response)[0].answer == "B"
    body["result"]["answers"][0]["optionId"] = "wrong"
    with pytest.raises(ValueError):
        resolve_answers(prompt, UserInputResponseV1.model_validate(body))


def test_normalizer_recognizes_only_typed_user_input_arguments():
    result = ActionNormalizer().normalize(
        {"name": "request_user_input", "args": {"questions": [{"title": "Explain"}]}}
    )
    assert (result.kind, result.risk) == ("internal", "read_only")
    assert "Explain" not in str(result.normalized_payload)
