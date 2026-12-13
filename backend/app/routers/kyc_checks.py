"""KYC check routes (mounted under /api/v1 by main.py)."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b2_schemas import AgentActionOut, KycCheckRequestResult
from app.schemas.case_schemas import IntegrationWorkOut
from app.schemas.common_schemas import Page
from app.services.agents.kyc_agent import KycAgent
from app.services.work_runner import run_work_ids

router = APIRouter(prefix="/cases/{case_id}/kyc-checks", tags=["kyc-checks"])


@router.get("", response_model=Page[AgentActionOut])
def list_kyc_checks(case_id: uuid.UUID, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
                    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> Page[AgentActionOut]:
    rows, total = KycAgent(db).list_checks(user, case_id, limit, offset)
    return Page[AgentActionOut](items=[AgentActionOut.model_validate(r) for r in rows], total=total, limit=limit, offset=offset)


@router.post("", status_code=201, response_model=KycCheckRequestResult)
def request_kyc_check(case_id: uuid.UUID, background: BackgroundTasks,
                      idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
                      user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> KycCheckRequestResult:
    work, replayed = KycAgent(db).request(user, case_id, idempotency_key)
    if not replayed and work.work_status == "Queued":
        background.add_task(run_work_ids, [work.integration_work_id])
    return KycCheckRequestResult(queued_work=IntegrationWorkOut.model_validate(work))


@router.get("/{agent_action_id}", response_model=AgentActionOut)
def get_kyc_check(case_id: uuid.UUID, agent_action_id: uuid.UUID, user: CurrentUser = Depends(get_current_user),
                  db: Session = Depends(get_db)) -> AgentActionOut:
    return AgentActionOut.model_validate(KycAgent(db).get_check(user, case_id, agent_action_id))
