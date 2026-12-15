"""Registration routes (mounted under /api/v1 by main.py)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser
from app.schemas.case_schemas import IntegrationWorkOut, LifecycleGateOut
from app.schemas.common_schemas import Page
from app.schemas.registration_schemas import (
    CorrectionRequestCreate,
    RegistrationResubmissionCreate,
    RegistrationSubmissionCreate,
    RegistrationSubmissionOut,
    RegistrationSubmissionResult,
    RegistrationValidatedRecord,
    ReviewTaskOut,
)
from app.services.registration_service import RegistrationService
from app.services.work_runner import run_work_ids

router = APIRouter(prefix="/cases/{case_id}/registration", tags=["registration"])


def _result(submission: object, gate: object, work: list[object]) -> RegistrationSubmissionResult:
    return RegistrationSubmissionResult(
        submission=RegistrationSubmissionOut.model_validate(submission), gate=LifecycleGateOut.model_validate(gate),
        queued_work=[IntegrationWorkOut.model_validate(w) for w in work],
    )


@router.get("/submissions", response_model=Page[RegistrationSubmissionOut])
def list_submissions(case_id: uuid.UUID, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
                     user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> Page[RegistrationSubmissionOut]:
    rows, total = RegistrationService(db).list_submissions(user, case_id, limit, offset)
    return Page[RegistrationSubmissionOut](items=[RegistrationSubmissionOut.model_validate(r) for r in rows], total=total, limit=limit, offset=offset)


@router.post("/submissions", status_code=201, response_model=RegistrationSubmissionResult)
def submit(case_id: uuid.UUID, body: RegistrationSubmissionCreate, background: BackgroundTasks,
           idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
           user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> RegistrationSubmissionResult:
    submission, gate, work, replayed = RegistrationService(db).submit(user, case_id, body, idempotency_key)
    if not replayed:
        background.add_task(run_work_ids, [w.integration_work_id for w in work])
    return _result(submission, gate, list(work))


@router.post("/resubmissions", status_code=201, response_model=RegistrationSubmissionResult)
def resubmit(case_id: uuid.UUID, body: RegistrationResubmissionCreate, background: BackgroundTasks,
             idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
             user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> RegistrationSubmissionResult:
    submission, gate, work, replayed = RegistrationService(db).resubmit(user, case_id, body, idempotency_key)
    if not replayed:
        background.add_task(run_work_ids, [w.integration_work_id for w in work])
    return _result(submission, gate, list(work))


@router.post("/validation-requests", status_code=201, response_model=IntegrationWorkOut)
def request_validation(case_id: uuid.UUID, background: BackgroundTasks, idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
                       user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> IntegrationWorkOut:
    work, replayed = RegistrationService(db).request_validation(user, case_id, idempotency_key)
    if not replayed:
        background.add_task(run_work_ids, [work.integration_work_id])
    return IntegrationWorkOut.model_validate(work)


@router.post("/correction-requests", status_code=201, response_model=ReviewTaskOut)
def request_correction(case_id: uuid.UUID, body: CorrectionRequestCreate, user: CurrentUser = Depends(get_current_user),
                       db: Session = Depends(get_db)) -> ReviewTaskOut:
    return ReviewTaskOut.model_validate(RegistrationService(db).request_correction(user, case_id, body))


@router.post("/validated", response_model=LifecycleGateOut)
def record_validated(case_id: uuid.UUID, body: RegistrationValidatedRecord, user: CurrentUser = Depends(get_current_user),
                     db: Session = Depends(get_db)) -> LifecycleGateOut:
    return LifecycleGateOut.model_validate(RegistrationService(db).record_validated(user, case_id, body))
