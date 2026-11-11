"""Read a position in an immutable tool result from the active graph's backend."""

from typing import Annotated

from langchain_core.tools import tool
from pydantic import BaseModel, ConfigDict, Field


class ResultReadInput(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    result_ref: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    position: int = Field(default=0, ge=0)


def result_path(result_ref: str) -> str:
    return f"/large_tool_results/context-{result_ref}.json"


def create_result_reader(backend):
    @tool("read_tool_result", args_schema=ResultReadInput, response_format="content_and_artifact")
    async def read_tool_result(result_ref: str, position: int = 0):
        """Continue a saved tool result in this conversation at its next_position.

        Stop at EOF. If next_position equals position, there is no room to
        advance in this context; do not repeat the same read in a loop.
        """
        [result] = await backend.adownload_files([result_path(result_ref)])
        if result.content is None:
            return "result_unavailable", None
        return "Read saved tool result.", {"result_ref": result_ref, "position": position}

    return read_tool_result
