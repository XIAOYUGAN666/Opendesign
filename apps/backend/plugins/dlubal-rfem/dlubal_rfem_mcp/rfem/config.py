"""RFEM configuration derives only from the validated Host envelope."""

from typing import Literal

from pydantic import Field, SecretStr

from dlubal_rfem_mcp.core.config import ExactModel, StartupEnvelope


class RFEMConfig(ExactModel):
    url: Literal["127.0.0.1"] = "127.0.0.1"
    api_port: Literal[9000] = 9000
    api_key: SecretStr = Field(repr=False)
    execution_state_file: str = Field(repr=False)

    @classmethod
    def from_envelope(cls, envelope: StartupEnvelope) -> "RFEMConfig":
        return cls(
            api_key=envelope.credential.value,
            execution_state_file=envelope.data.executionDatabase,
        )
