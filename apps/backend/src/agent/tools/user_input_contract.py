"""Authority for the model-facing prompt and both user-input reply paths."""

from __future__ import annotations

from typing import Annotated, Literal
from uuid import NAMESPACE_URL, UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

WAIT_TOOL = "request_user_input"
ASYNC_TOOL = "request_user_input_async"
USER_INPUT_TOOLS = frozenset({WAIT_TOOL, ASYNC_TOOL})
USER_INPUT_UI = "user_input"
USER_INPUT_ARTIFACT: Literal["user_input_result"] = "user_input_result"
USER_INPUT_MAIL = "user_input_reply"

Mode = Literal["blocking", "async"]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=256)]
ReplyText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4096)]
LocalId = Annotated[str, StringConstraints(pattern=r"^q[1-3](?:-o[1-3])?$")]


class Exact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class UserInputQuestionArgs(Exact):
    title: Title
    options: Annotated[list[Label], Field(min_length=1, max_length=3)] | None = None


class UserInputArgs(Exact):
    questions: Annotated[list[UserInputQuestionArgs], Field(min_length=1, max_length=3)]


class UserInputOption(Exact):
    optionId: LocalId
    label: Label


class UserInputQuestion(Exact):
    questionId: LocalId
    title: Title
    options: Annotated[list[UserInputOption], Field(max_length=3)]


# JSON stored by LangGraph and sent by the browser represents UUIDs as strings.
WireUuid = Annotated[UUID, Field(strict=False)]


class UserInputPromptV1(Exact):
    kind: Literal["user_input"] = "user_input"
    schemaVersion: Literal[1] = 1
    mode: Mode
    requestId: WireUuid
    threadId: WireUuid
    logicalRunId: WireUuid
    questions: Annotated[list[UserInputQuestion], Field(min_length=1, max_length=3)]


class OptionAnswer(Exact):
    questionId: LocalId
    kind: Literal["option"]
    optionId: LocalId


class TextAnswer(Exact):
    questionId: LocalId
    kind: Literal["text"]
    text: ReplyText


Answer = Annotated[OptionAnswer | TextAnswer, Field(discriminator="kind")]


class Answered(Exact):
    kind: Literal["answered"]
    answers: Annotated[list[Answer], Field(min_length=1, max_length=3)]


class Skipped(Exact):
    kind: Literal["skipped"]


UserInputResultV1 = Annotated[Answered | Skipped, Field(discriminator="kind")]


class UserInputResponseV1(Exact):
    requestId: WireUuid
    messageId: WireUuid
    result: UserInputResultV1


class ResolvedAnswer(Exact):
    question: Title
    answer: ReplyText


class UserInputHistoryV1(Exact):
    kind: Literal["user_input_result"] = USER_INPUT_ARTIFACT
    schemaVersion: Literal[1] = 1
    requestId: WireUuid
    status: Literal["answered", "skipped"]
    answers: Annotated[list[ResolvedAnswer], Field(max_length=3)]


def build_prompt(
    args: UserInputArgs, *, thread_id: UUID, logical_run_id: UUID, tool_call_id: str, mode: Mode
) -> UserInputPromptV1:
    request_id = uuid5(NAMESPACE_URL, f"user-input:{thread_id}:{logical_run_id}:{tool_call_id}")
    return UserInputPromptV1(
        mode=mode,
        requestId=request_id,
        threadId=thread_id,
        logicalRunId=logical_run_id,
        questions=[
            UserInputQuestion(
                questionId=f"q{index}",
                title=question.title,
                options=[
                    UserInputOption(optionId=f"q{index}-o{option}", label=label)
                    for option, label in enumerate(question.options or (), 1)
                ],
            )
            for index, question in enumerate(args.questions, 1)
        ],
    )


def resolve_answers(
    prompt: UserInputPromptV1, response: UserInputResponseV1
) -> list[ResolvedAnswer]:
    if prompt.requestId != response.requestId:
        raise ValueError("questionStale")
    if isinstance(response.result, Skipped):
        return []
    submitted = {answer.questionId: answer for answer in response.result.answers}
    if len(submitted) != len(response.result.answers) or set(submitted) != {
        question.questionId for question in prompt.questions
    }:
        raise ValueError("questionResponseInvalid")
    results = []
    for question in prompt.questions:
        answer = submitted[question.questionId]
        if isinstance(answer, OptionAnswer):
            label = next(
                (value.label for value in question.options if value.optionId == answer.optionId),
                None,
            )
            if label is None:
                raise ValueError("questionResponseInvalid")
        else:
            label = answer.text
        results.append(ResolvedAnswer(question=question.title, answer=label))
    return results


def resolve_history(prompt: UserInputPromptV1, response: UserInputResponseV1) -> UserInputHistoryV1:
    return UserInputHistoryV1(
        requestId=prompt.requestId,
        status=response.result.kind,
        answers=resolve_answers(prompt, response),
    )
