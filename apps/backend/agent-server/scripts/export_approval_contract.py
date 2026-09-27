"""Export authoritative approval/profile types, including the installed HITL types."""

import json

from pydantic import BaseModel

from app.agent.params.middleware.approval.interrupts import (
    ApprovalActionRequest,
    ApprovalInterruptPayload,
    ApprovalInterruptResponse,
)
from app.permission_profile.types import ApplicationPermissionProfileSnapshot


class ApprovalContract(BaseModel):
    action: ApprovalActionRequest
    request: ApprovalInterruptPayload
    response: ApprovalInterruptResponse
    profile: ApplicationPermissionProfileSnapshot


if __name__ == "__main__":
    print(json.dumps(ApprovalContract.model_json_schema(), ensure_ascii=True))
