import asyncio
from collections.abc import AsyncIterator
from typing_extensions import TypedDict

from langchain_core.callbacks import AsyncCallbackManagerForLLMRun
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGenerationChunk
from langgraph.graph import END, START, MessagesState, StateGraph

_marker_fault_consumed = False
FULL_ANSWER = "OpenDesign deterministic streamed answer for Workbench verification."
PARTIAL_ANSWER = "OpenDesign partial answer retained before transport failure."


class WorkbenchState(MessagesState):
    fault_pending: bool


class WorkbenchChatModel(FakeListChatModel):
    """Stream a one-shot partial marker, then the complete answer."""

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: object,
    ) -> AsyncIterator[ChatGenerationChunk]:
        global _marker_fault_consumed
        user_text = " ".join(str(message.content) for message in messages)
        fault_pending = "保留中断文本" in user_text and not _marker_fault_consumed
        if fault_pending:
            _marker_fault_consumed = True
        response = PARTIAL_ANSWER if fault_pending else FULL_ANSWER
        for index, character in enumerate(response):
            await asyncio.sleep(0.02)
            yield ChatGenerationChunk(
                message=AIMessageChunk(
                    content=character,
                    chunk_position="last" if index == len(response) - 1 else None,
                )
            )


model = WorkbenchChatModel(responses=[FULL_ANSWER])


async def model_node(state: WorkbenchState) -> dict[str, object]:
    """Emit a streamed, checkpointable answer and its fault marker."""

    user_text = " ".join(str(message.content) for message in state["messages"])
    fault_pending = "保留中断文本" in user_text and not _marker_fault_consumed
    chunks: list[str] = []
    async for chunk in model.astream(state["messages"]):
        chunks.append(str(chunk.content))
    return {"messages": [AIMessage(content="".join(chunks))], "fault_pending": fault_pending}


def fault_node(state: WorkbenchState) -> dict[str, list[BaseMessage]]:
    """Fail only after the partial model node has been checkpointed."""

    if state.get("fault_pending", False):
        raise RuntimeError("deterministic Workbench stream fault")
    return {}


builder = StateGraph(WorkbenchState)
builder.add_node("model", model_node)
builder.add_node("fault", fault_node)
builder.add_edge(START, "model")
builder.add_edge("model", "fault")
builder.add_edge("fault", END)
agent = builder.compile()
