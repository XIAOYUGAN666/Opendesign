# Generated from Host plugin-configuration.schema.json; do not edit.
# Host SHA256: aaadfa43f3bb0364598a76512d05a900249f6dbc3e1ed42afcdc8b00ac1a067e

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr


class SecretSlotStatusV1(BaseModel):
    model_config = ConfigDict(
        extra='forbid',
    )
    componentId: StrictStr
    configured: StrictBool
    fieldId: StrictStr
    requiredForEngineering: StrictBool
    revision: StrictInt = Field(..., ge=0, le=9007199254740991)


class PluginConfigurationV1(BaseModel):
    model_config = ConfigDict(
        extra='forbid',
    )
    configurationSchema: Any
    effectiveResourceRevision: StrictInt = Field(..., ge=0, le=9007199254740991)
    ordinarySchema: Any
    packageId: StrictStr
    pendingApply: StrictBool
    revision: StrictInt = Field(..., ge=0, le=9007199254740991)
    schemaVersion: StrictInt = Field(..., ge=0)
    secretSlots: list[SecretSlotStatusV1]
    values: Any
