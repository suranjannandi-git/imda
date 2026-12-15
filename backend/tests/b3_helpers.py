"""Shared helpers for B3 tests: real endpoints, real seed logins, seeded case ids."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models import PolicyReference
from app.seed_data.b1_builder import uid, user_id

NW_HELD = uid("case:nw_held")
LAKSHMI = uid("case:lakshmi")
BRIGHTLINE = uid("case:brightline")
HARBOR = uid("case:harbor")
KYC_TASK = uid("task:nw_held:kyc")
BANK_TASK = uid("task:nw_held:bank")
MDG_EXCEPTION = uid("exc:harbor:mdg")
LOGIN_USER = {login: user_id(login) for login in ("anita.rao", "meera.iyer", "farah.khan", "kiran.shah", "rahul.menon", "sana.owner", "arjun.audit")}


def key() -> dict[str, str]:
    return {"Idempotency-Key": uuid.uuid4().hex}


def ratify_channel_consent(db: Session) -> None:
    row = db.get(PolicyReference, "notification.channel_consent")
    assert row is not None
    row.value_status = "Ratified"
    row.value_text = "All four channels with recorded consent"
    db.commit()


def ids(items: list[dict[str, Any]], field: str) -> set[str]:
    return {str(i[field]) for i in items}
