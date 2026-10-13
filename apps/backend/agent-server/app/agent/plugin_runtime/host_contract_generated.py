# Generated from Host plugin-configuration.schema.json; do not edit.
# Host SHA256: c3f0ad94c2590ed5a1ace8998a3d61a2a42ed89a9c2488e609573a88557c202b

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
    status: Literal['missingSecret', 'storedUnverified', 'softwareUnavailable', 'unsupportedSoftwareVersion', 'verifying', 'authenticationFailed', 'authorizationRestricted', 'quotaRestricted', 'apiAccessRestricted', 'connected']


class PluginConfigurationV1(BaseModel):
    model_config = ConfigDict(
        extra='forbid',
    )
    configurationSchema: Any
    ordinarySchema: Any
    packageId: StrictStr
    revision: StrictInt = Field(..., ge=0, le=9007199254740991)
    schemaVersion: StrictInt = Field(..., ge=0)
    secretSlots: list[SecretSlotStatusV1]
    values: Any
