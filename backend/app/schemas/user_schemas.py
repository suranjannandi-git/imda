"""User and participant transport DTOs."""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

BaseRoleName = Literal[
    "supplier_user", "procurement_coordinator", "finance_tax_reviewer", "compliance_risk_reviewer",
    "operations_user", "system_owner", "audit_reviewer", "administrator",
]
ParticipantRoleName = Literal[
    "supplier_user", "procurement_coordinator", "finance_tax_reviewer", "compliance_risk_reviewer",
    "operations_user", "system_owner", "audit_reviewer",
]


class UserAccountCreate(BaseModel):
    login_name: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=12, max_length=256, repr=False)
    display_name: str = Field(min_length=1, max_length=200)
    user_type: Literal["supplier", "staff"]
    base_role: BaseRoleName
    supplier_org_id: uuid.UUID | None = None


class CaseParticipantCreate(BaseModel):
    user_id: uuid.UUID
    participant_role: ParticipantRoleName
    starts_at: dt.datetime | None = None
    ends_at: dt.datetime | None = None


class ParticipantRevocation(BaseModel):
    revocation_reason: str = Field(min_length=1, max_length=300)


class CaseParticipantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    participant_id: uuid.UUID
    case_id: uuid.UUID
    user_id: uuid.UUID
    participant_role: str
    participation_status: str
    assigned_by_user_id: uuid.UUID
    assigned_at: dt.datetime
    starts_at: dt.datetime
    ends_at: dt.datetime | None = None
    revoked_at: dt.datetime | None = None
    revoked_by_user_id: uuid.UUID | None = None
    revocation_reason: str | None = None
