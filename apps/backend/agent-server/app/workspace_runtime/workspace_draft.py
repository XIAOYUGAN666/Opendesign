from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class DraftReference(BaseModel):
    """Checkpoint-safe pointer to one sealed conversation overlay revision."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    schema_version: Literal[1] = Field(default=1, alias="schemaVersion")
    task_id: UUID = Field(alias="taskId")
    overlay_version: int = Field(alias="overlayVersion", ge=1, strict=True)
    logical_run_id: UUID = Field(alias="logicalRunId")
    interrupt_id: str = Field(
        alias="interruptId", min_length=1, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$"
    )

    def storage_value(self) -> dict[str, object]:
        return self.model_dump(mode="json", by_alias=True)

    @classmethod
    def from_storage(cls, value: object) -> DraftReference:
        try:
            return cls.model_validate(value)
        except ValidationError as error:
            raise ValueError("invalid workspace draft reference") from error
