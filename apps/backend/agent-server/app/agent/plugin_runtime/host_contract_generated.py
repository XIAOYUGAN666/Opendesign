# Generated from Host plugin-configuration.schema.json; do not edit.
# Host SHA256: be15d454060b63c490cf4e923656f7eca84f9c0bc9a02f99a12bca71d3c8c56a

from __future__ import annotations

from typing import Any, Literal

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
    status: Literal['unverified', 'missingSecret', 'storedUnverified', 'softwareUnavailable', 'unsupportedSoftwareVersion', 'verifying', 'authenticationFailed', 'authorizationRestricted', 'quotaRestricted', 'apiAccessRestricted', 'connected']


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
