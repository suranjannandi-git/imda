"""Report routes (read-only, labelled measures)."""

from __future__ import annotations

import datetime as dt
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b2_schemas import ReportMeasureDefinitionOut, ReportMeasureResult
from app.services.reporting_service import ReportingService

router = APIRouter(prefix="/reports/measures", tags=["reports"])

MeasureKey = Literal["case_flow", "pending_age", "handoff_count", "evidence_completeness", "exception_patterns"]


@router.get("", response_model=list[ReportMeasureDefinitionOut])
def list_report_measures(user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> list[ReportMeasureDefinitionOut]:
    return [ReportMeasureDefinitionOut.model_validate(d) for d in ReportingService(db).definitions(user)]


@router.get("/{measure_key}", response_model=ReportMeasureResult)
def get_report_measure(
    measure_key: MeasureKey, as_of: dt.datetime | None = None, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
    user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db),
) -> ReportMeasureResult:
    return ReportingService(db).measure(user, measure_key, as_of, limit, offset)
