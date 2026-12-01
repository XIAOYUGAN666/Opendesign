"""Validate question responses against the current server-owned interrupt."""

from src.agent.tools.user_input_contract import (
    UserInputPromptV1,
    UserInputResponseV1,
    resolve_answers,
)


def validate_user_input_resume(
    prompt: UserInputPromptV1, response: UserInputResponseV1
) -> dict[str, object]:
    if prompt.mode != "blocking":
        raise ValueError("questionResponseInvalid")
    resolve_answers(prompt, response)
    return response.model_dump(mode="json")
