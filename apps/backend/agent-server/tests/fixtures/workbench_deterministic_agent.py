from collections.abc import AsyncIterator, Iterator

from langchain.agents import create_agent
from langchain_core.callbacks import (
    AsyncCallbackManagerForLLMRun,
    CallbackManagerForLLMRun,
)
from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import BaseMessage
from langchain_core.outputs import ChatGenerationChunk

_marker_fault_consumed = False


class WorkbenchChatModel(FakeListChatModel):
    """Deterministic model with a one-shot partial-stream failure marker."""

    @staticmethod
    def _fault_requested(messages: list[BaseMessage]) -> bool:
        global _marker_fault_consumed
        if _marker_fault_consumed:
            return False
        if any("保留中断文本" in str(message.content) for message in messages):
            _marker_fault_consumed = True
            return True
        return False

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: object,
    ) -> Iterator[ChatGenerationChunk]:
        previous = self.error_on_chunk_number
        if self._fault_requested(messages):
            self.error_on_chunk_number = 5
        try:
            yield from super()._stream(messages, stop, run_manager, **kwargs)
        finally:
            self.error_on_chunk_number = previous

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: AsyncCallbackManagerForLLMRun | None = None,
        **kwargs: object,
    ) -> AsyncIterator[ChatGenerationChunk]:
        previous = self.error_on_chunk_number
        if self._fault_requested(messages):
            self.error_on_chunk_number = 5
        try:
            async for chunk in super()._astream(messages, stop, run_manager, **kwargs):
                yield chunk
        finally:
            self.error_on_chunk_number = previous


model = WorkbenchChatModel(
    responses=[
        "OpenDesign deterministic streamed answer for Workbench verification."
    ],
    sleep=0.02,
)

agent = create_agent(model=model, tools=[])
