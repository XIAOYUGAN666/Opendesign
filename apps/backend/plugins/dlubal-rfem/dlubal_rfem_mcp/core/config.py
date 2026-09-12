"""Exact Host-owned startup contract; no environment/config discovery."""

from pathlib import PureWindowsPath
from typing import Annotated, Literal, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    SecretStr,
    field_validator,
    model_validator,
)

PositiveRevision = Annotated[int, Field(strict=True, ge=1, le=2**53 - 1)]
Digest = Annotated[str, Field(pattern=r"^sha256:[a-f0-9]{64}$")]


class ExactModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, hide_input_in_errors=True, strict=True
    )


class BindSettings(ExactModel):
    host: Literal["127.0.0.1"]
    port: Annotated[int, Field(strict=True, ge=1024, le=65535)]
    path: Literal["/mcp"]


class Credential(ExactModel):
    fieldId: Literal["dlubal-api-key"]
    revision: PositiveRevision
    value: SecretStr = Field(repr=False)

    @field_validator("value")
    @classmethod
    def validate_value(cls, value: SecretStr) -> SecretStr:
        plain = value.get_secret_value()
        if not 1 <= len(plain) <= 4096 or any(ord(char) < 32 for char in plain):
            raise ValueError("credentialMissing")
        return value


class DataSettings(ExactModel):
    executionDatabase: str = Field(repr=False, min_length=1, max_length=32767)

    @field_validator("executionDatabase")
    @classmethod
    def canonical_local_file(cls, value: str) -> str:
        path = PureWindowsPath(value)
        if (
            not path.is_absolute()
            or len(path.drive) != 2
            or path.drive[1] != ":"
            or ".." in path.parts
            or any(ord(char) < 32 for char in value)
            or ":" in value[2:]
            or path.name in ("", ".")
        ):
            raise ValueError("invalidDataPath")
        return value


class SoftwareSettings(ExactModel):
    safeIdentity: str = Field(pattern=r"^si_[a-zA-Z0-9_-]{1,128}$")
    build: Literal["6.14.0013.249"]


class StartupEnvelope(ExactModel):
    schemaVersion: Literal[1]
    connectorInstanceId: str = Field(pattern=r"^ci_[a-f0-9]{32}$")
    generation: PositiveRevision
    bind: BindSettings
    bearerToken: SecretStr = Field(repr=False)
    credential: Credential
    data: DataSettings
    software: SoftwareSettings
    providerBuildId: Digest

    @field_validator("schemaVersion", mode="before")
    @classmethod
    def integer_schema(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("invalidSchemaVersion")
        return value

    @field_validator("bearerToken")
    @classmethod
    def bounded_token(cls, value: SecretStr) -> SecretStr:
        plain = value.get_secret_value()
        if (
            not 32 <= len(plain) <= 512
            or not plain.isascii()
            or not all(char.isalnum() or char in "_-" for char in plain)
        ):
            raise ValueError("invalidBearer")
        return value

    @model_validator(mode="after")
    def separate_credentials(self) -> Self:
        if (
            self.bearerToken.get_secret_value()
            == self.credential.value.get_secret_value()
        ):
            raise ValueError("credentialsMustDiffer")
        return self
