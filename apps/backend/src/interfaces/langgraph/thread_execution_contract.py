from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, RootModel, model_validator

from src.agent.tools.user_input_contract import UserInputResultV1


class ExactModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, hide_input_in_errors=True
    )


OperationId = Annotated[
    str,
    Field(pattern=r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"),
]
SafeReference = Annotated[str, Field(min_length=1, max_length=256)]


class EndTaskRequestV1(ExactModel):
    threadId: OperationId
    checkpointId: SafeReference
    interruptIds: list[SafeReference] = Field(min_length=1, max_length=64)
    requestId: OperationId

    @model_validator(mode="after")
    def unique_interrupts(self):
        if len(set(self.interruptIds)) != len(self.interruptIds):
            raise ValueError("duplicateInterrupt")
        return self


class EndTaskResultV1(ExactModel):
    threadId: OperationId
    requestId: OperationId
    status: Literal["ending", "ended", "externalResultUnknown"]


class EndTaskStateV1(ExactModel):
    """Safe read of the existing coordinator intent, never permission to replay."""

    threadId: OperationId
    result: EndTaskResultV1 | None
    continuation: EndTaskRequestV1 | None

    @model_validator(mode="after")
    def matching_intent(self):
        if self.result is None:
            if self.continuation is not None:
                raise ValueError("missingEndResult")
        elif self.result.threadId != self.threadId:
            raise ValueError("endThreadMismatch")
        elif self.result.status == "ending":
            if (
                self.continuation is None
                or self.continuation.threadId != self.threadId
                or self.continuation.requestId != self.result.requestId
            ):
                raise ValueError("endIntentMismatch")
        elif self.continuation is not None:
            raise ValueError("endContinuationForbidden")
        return self


class RootPauseRequest(ExactModel):
    transportRunId: OperationId
    paused: bool


class RootPauseState(ExactModel):
    threadId: OperationId
    logicalTurnId: OperationId
    state: Literal["running", "pausing", "paused"]


class SteerRequest(ExactModel):
    messageId: OperationId
    expectedLogicalTurnId: OperationId
    text: Annotated[str, Field(min_length=1, max_length=100_000)]

    @model_validator(mode="after")
    def nonempty_text(self):
        if not self.text.strip():
            raise ValueError("emptySteerInput")
        return self


class UserInputSteerRequest(ExactModel):
    kind: Literal["user_input_reply"]
    messageId: OperationId
    requestId: OperationId
    expectedLogicalTurnId: OperationId
    result: UserInputResultV1


class SteerInput(RootModel[SteerRequest | UserInputSteerRequest]):
    pass


class SteerReceipt(ExactModel):
    threadId: OperationId
    logicalTurnId: OperationId
    messageId: OperationId
    status: Literal["accepted"]


class UserInputSteerReceipt(SteerReceipt):
    requestId: OperationId


class SteerOutput(RootModel[UserInputSteerReceipt | SteerReceipt]):
    pass
