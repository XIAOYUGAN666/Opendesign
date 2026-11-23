"""Signed package contributions to the installed plugin settings dialog."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Id = Annotated[str, StringConstraints(min_length=1, max_length=64, pattern=r"^[A-Za-z][A-Za-z0-9_-]*$")]
Label = Annotated[str, StringConstraints(min_length=1, max_length=100)]
Scalar = str | bool | int | float | None


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class SettingsBoolean(StrictModel):
    id: Id
    label: Label
    type: Literal["boolean"]
    default: bool


class SettingsInteger(StrictModel):
    id: Id
    label: Label
    type: Literal["integer"]
    default: int
    minimum: int
    maximum: int

    @model_validator(mode="after")
    def valid_interval(self):
        if not self.minimum <= self.default <= self.maximum:
            raise ValueError("invalidSettingsArgument")
        return self


SettingsArgument = SettingsBoolean | SettingsInteger


class SettingsCommand(StrictModel):
    id: Id
    label: Label
    arguments: Annotated[list[SettingsArgument], Field(max_length=8)] = []
    timeoutSeconds: Annotated[int, Field(ge=1, le=600)] = 30


class SettingsField(StrictModel):
    id: Id
    label: Label


class SettingsActions(StrictModel):
    connectionLabel: Label
    commandsLabel: Label
    statusAction: Id
    locateAction: SettingsField | None = None
    fields: Annotated[list[SettingsField], Field(max_length=24)]
    clientFields: Annotated[list[SettingsField], Field(max_length=24)] = []
    toolSettings: Annotated[list[Id], Field(max_length=32)] = []
    commands: Annotated[list[SettingsCommand], Field(max_length=16)]

    @model_validator(mode="after")
    def unique_ids(self):
        ids = [self.statusAction, *(command.id for command in self.commands)]
        if self.locateAction:
            ids.append(self.locateAction.id)
        fields = {field.id for field in self.fields}
        if len(set(ids)) != len(ids) or len(fields) != len(self.fields):
            raise ValueError("invalidSettingsAction")
        for command in self.commands:
            names = [argument.id for argument in command.arguments]
            if len(set(names)) != len(names) or "instanceId" in names:
                raise ValueError("invalidSettingsArgument")
        return self

    def normalize(self, request: "SettingsActionRequest") -> dict:
        if request.action == self.statusAction and not request.arguments and request.instanceId is None:
            return {}
        command = next((command for command in self.commands if command.id == request.action), None)
        locate = self.locateAction is not None and self.locateAction.id == request.action
        if not request.instanceId or (command is None and not locate):
            raise ValueError("invalidSettingsAction")
        arguments = {item.id: item for item in command.arguments} if command else {}
        if request.arguments.keys() - arguments.keys():
            raise ValueError("invalidSettingsArgument")
        result = {"instanceId": request.instanceId}
        for name, declaration in arguments.items():
            value = request.arguments.get(name, declaration.default)
            if isinstance(declaration, SettingsBoolean):
                valid = type(value) is bool
            else:
                valid = type(value) is int and declaration.minimum <= value <= declaration.maximum
            if not valid:
                raise ValueError("invalidSettingsArgument")
            result[name] = value
        return result


class SettingsActionRequest(StrictModel):
    action: Id
    instanceId: Annotated[str, StringConstraints(min_length=1, max_length=128, pattern=r"^[A-Za-z0-9:_-]+$")] | None = None
    arguments: dict[Id, bool | int] = {}


class SettingsInstance(StrictModel):
    id: Annotated[str, StringConstraints(min_length=1, max_length=128)]
    label: Annotated[str, StringConstraints(min_length=1, max_length=300)]
    fields: dict[Id, Scalar]
    primary: bool = False
    actionsAvailable: bool = True
    clients: Annotated[list[dict[Id, Scalar]], Field(max_length=32)] = []


class SettingsActionResult(StrictModel):
    type: Literal["completed", "failed"]
    items: Annotated[list[SettingsInstance], Field(max_length=64)] | None = None
    output: Annotated[str, StringConstraints(max_length=48_000)] | None = None
    message: Annotated[str, StringConstraints(max_length=400)] | None = None
    reason: Id | None = None
