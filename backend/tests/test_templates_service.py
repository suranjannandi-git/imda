"""Supplier message templates: every template is free of approval and internal wording."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from app.exceptions import ValidationFailedError
from app.models import SupplierMessageTemplate
from app.repositories.b2_repository import TemplateRepository
from app.services.gate_guard_service import HOLD_ORDER
from app.services.supplier_status_service import FALLBACK_BY_HOLD, assert_template_safe, wording_violations


def test_every_seeded_template_is_safe(seeded: None, db_session: Session) -> None:
    templates = TemplateRepository(db_session).all()
    assert len(templates) >= 8
    for t in templates:
        assert not t.contains_internal_detail and not t.represents_approval
        assert_template_safe(t)
        assert wording_violations(f"{t.subject_text} {t.body_text} {t.requested_action_text or ''}") == [], t.template_key


def test_not_an_approval_is_the_only_allowed_approval_wording() -> None:
    assert wording_violations("This is not an approval.") == []
    assert wording_violations("Your registration is approved") == ["approved"]
    assert wording_violations("Pending KYC with the compliance queue") == ["compliance", "kyc", "queue"]
    assert wording_violations("Registration validated") == ["validated"]


@pytest.mark.parametrize("field", ["contains_internal_detail", "represents_approval"])
def test_unsafe_flags_are_refused(field: str) -> None:
    template = SupplierMessageTemplate(template_key="t", channel_scope="any", subject_text="Hello", body_text="Hello there", **{field: True})
    with pytest.raises(ValidationFailedError):
        assert_template_safe(template)


def test_forbidden_wording_is_refused() -> None:
    template = SupplierMessageTemplate(template_key="t", channel_scope="any", subject_text="Approved", body_text="Your KYC is approved")
    with pytest.raises(ValidationFailedError):
        assert_template_safe(template)


def test_hold_reason_mapping_points_at_real_templates(seeded: None, db_session: Session) -> None:
    repo = TemplateRepository(db_session)
    for hold in HOLD_ORDER:
        assert repo.by_hold(hold) is not None or repo.get(FALLBACK_BY_HOLD.get(hold, "registration_in_progress")) is not None, hold
    for key in set(FALLBACK_BY_HOLD.values()):
        assert repo.get(key) is not None, key
