"""Audit service input DTO (service-layer contract for AuditService.record)."""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, model_validator

Severity = Literal["info", "notice", "warning", "error", "critical"]
ActorType = Literal["user", "agent", "retained_system", "system"]
AgentType = Literal["orchestrator", "prefill", "kyc"]
OutcomeClass = Literal[
    "agent_assistance", "accountable_human_outcome", "retained_system_outcome",
    "integration_event", "security_event", "system_event",
]


class AuditEventIn(BaseModel):
    case_id: uuid.UUID | None = None
    event_type: str
    severity: Severity = "info"
    entity_type: str
    entity_id: str | None = None
    actor_type: ActorType
    actor_user_id: uuid.UUID | None = None
    agent_type: AgentType | None = None
    outcome_class: OutcomeClass
    source_reference: str | None = None
    purpose: str | None = None
    prior_status: str | None = None
    resulting_status: str | None = None
    accountable_outcome: str | None = None
    override_or_escalation: str | None = None
    reason_reference: str | None = None
    correlation_id: str

    @model_validator(mode="after")
    def _agent_rules(self) -> AuditEventIn:
        if (self.actor_type == "agent") != (self.agent_type is not None):
            raise ValueError("agent_type is required exactly when actor_type is agent")
        if self.actor_type == "agent" and self.outcome_class != "agent_assistance":
            raise ValueError("an agent actor can only record agent_assistance")
        return self
