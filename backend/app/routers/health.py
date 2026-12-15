"""Health routes, mounted at the root (no /api/v1 prefix)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.common_schemas import HealthStatus
from app.services.health_service import HealthService

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthStatus)
def liveness() -> HealthStatus:
    return HealthStatus(**HealthService().liveness())


@router.get("/health/ready", response_model=HealthStatus)
def readiness(db: Session = Depends(get_db)) -> HealthStatus:
    return HealthStatus(**HealthService(db).readiness())
