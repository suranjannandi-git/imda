"""Supplier-safe status route."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.middleware.session_auth import get_current_user
from app.schemas.auth_schemas import CurrentUser
from app.schemas.b2_schemas import SupplierStatus
from app.services.supplier_status_service import SupplierStatusService

router = APIRouter(prefix="/cases/{case_id}/supplier-status", tags=["supplier-status"])


@router.get("", response_model=SupplierStatus)
def get_supplier_status(case_id: uuid.UUID, user: CurrentUser = Depends(get_current_user), db: Session = Depends(get_db)) -> SupplierStatus:
    return SupplierStatusService(db).status(user, case_id)
