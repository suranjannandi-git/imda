"""Case and participant lookups used by AuthorizationService."""

from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.models import CaseParticipant, OnboardingCase


class CaseAccessRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_case(self, case_id: uuid.UUID) -> OnboardingCase | None:
        return self.db.get(OnboardingCase, case_id)

    def active_participant_roles(self, case_id: uuid.UUID, user_id: uuid.UUID, now: dt.datetime) -> list[str]:
        stmt = select(CaseParticipant.participant_role).where(
            CaseParticipant.case_id == case_id,
            CaseParticipant.user_id == user_id,
            CaseParticipant.participation_status == "Active",
            CaseParticipant.revoked_at.is_(None),
            CaseParticipant.starts_at <= now,
            or_(CaseParticipant.ends_at.is_(None), CaseParticipant.ends_at > now),
        )
        return list(self.db.scalars(stmt))
