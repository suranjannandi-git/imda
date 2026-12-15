"""Evidence routes (mounted under /api/v1 by main.py)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser
from app.schemas.common_schemas import Page
from app.schemas.registration_schemas import EvidenceDocumentCreate, EvidenceReferenceOut
from app.services.information_service import EvidenceService

router = APIRouter(prefix="/cases/{case_id}/evidence", tags=["evidence"])


@router.get("", response_model=Page[EvidenceReferenceOut])
def list_evidence(case_id: uuid.UUID, evidence_type: str | None = Query(None, max_length=30), limit: int = Query(50, ge=1, le=200),
                  offset: int = Query(0, ge=0), user: CurrentUser = Depends(get_current_user),
                  db: Session = Depends(get_db)) -> Page[EvidenceReferenceOut]:
    rows, total = EvidenceService(db).list(user, case_id, evidence_type, limit, offset)
    return Page[EvidenceReferenceOut](items=[EvidenceReferenceOut.model_validate(r) for r in rows], total=total, limit=limit, offset=offset)


@router.post("", status_code=201, response_model=EvidenceReferenceOut)
def register_evidence(case_id: uuid.UUID, body: EvidenceDocumentCreate, user: CurrentUser = Depends(get_current_user),
                      db: Session = Depends(get_db)) -> EvidenceReferenceOut:
    return EvidenceReferenceOut.model_validate(EvidenceService(db).register(user, case_id, body))
