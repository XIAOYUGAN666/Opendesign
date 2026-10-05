from __future__ import annotations

from dataclasses import dataclass, field

from app.agent.params.middleware.approval.types import ActionIdentity


@dataclass(slots=True)
class AuditRecorder:
    """Injectable hash-only audit sink; it deliberately owns no persistence policy."""

    events: list[dict[str, object]] = field(default_factory=list)

    def record(
        self,
        *,
        identity: ActionIdentity,
        route: str,
        status: str,
        reason_code: str,
    ) -> None:
        self.events.append(
            {
                "identity": identity.storage_value(),
                "route": route,
                "status": status,
                "reasonCode": reason_code,
            }
        )
