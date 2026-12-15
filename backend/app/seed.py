"""Idempotent seed: reference data (also seeded by migration 0007) and, outside production, demo personas.

Run with `python -m app.seed`. Re-running changes nothing.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import (
    PolicyReference,
    RegistrationFieldDefinition,
    ReportMeasureDefinition,
    SupplierMessageTemplate,
    SupplierOrganization,
    UserAccount,
)
from app.security import hash_password
from app.seed_data.personas import PERSONAS, SUPPLIER_BY_KEY, SUPPLIERS
from app.seed_data.reference_data import FIELD_DEFINITIONS, MESSAGE_TEMPLATES, POLICIES, REPORT_MEASURES


def seed_reference_data(db: Session) -> None:
    for key, domain, description, value, status, owner, source in POLICIES:
        if db.get(PolicyReference, key) is None:
            db.add(PolicyReference(
                policy_key=key, policy_domain=domain, description=description, value_text=value,
                value_status=status, decision_owner=owner, source_reference=source,
            ))
    db.flush()
    for key, label, required, classification, order in FIELD_DEFINITIONS:
        if db.get(RegistrationFieldDefinition, key) is None:
            db.add(RegistrationFieldDefinition(
                field_key=key, label=label, is_required=required, classification=classification, display_order=order,
            ))
    for tkey, scope, hold, subject, body, action in MESSAGE_TEMPLATES:
        if db.get(SupplierMessageTemplate, tkey) is None:
            db.add(SupplierMessageTemplate(
                template_key=tkey, channel_scope=scope, hold_reason_code=hold, subject_text=subject,
                body_text=body, requested_action_text=action,
            ))
    for mkey, name, definition, entities, owner in REPORT_MEASURES:
        if db.get(ReportMeasureDefinition, mkey) is None:
            db.add(ReportMeasureDefinition(
                measure_key=mkey, measure_name=name, definition_text=definition, source_entities=entities,
                definition_owner=owner,
            ))
    db.flush()


def seed_personas(db: Session, password: str) -> None:
    for supplier in SUPPLIERS:
        if db.get(SupplierOrganization, supplier.supplier_org_id) is None:
            db.add(SupplierOrganization(
                supplier_org_id=supplier.supplier_org_id, supplier_reference=supplier.supplier_reference,
                legal_entity_name=supplier.legal_entity_name, tax_identifier=supplier.tax_identifier,
                country_code=supplier.country_code,
            ))
    db.flush()
    password_hash: str | None = None
    for persona in PERSONAS:
        existing = db.scalar(select(UserAccount).where(UserAccount.login_name == persona.login_name))
        if existing is not None:
            continue
        if password_hash is None:
            password_hash = hash_password(password)  # one bcrypt hash shared by all demo personas
        org_id = SUPPLIER_BY_KEY[persona.supplier_key].supplier_org_id if persona.supplier_key else None
        db.add(UserAccount(
            user_id=persona.user_id, login_name=persona.login_name, password_hash=password_hash,
            display_name=persona.display_name, user_type=persona.user_type, base_role=persona.base_role,
            supplier_org_id=org_id,
        ))
    db.flush()


def seed_database(db: Session, include_personas: bool | None = None) -> None:
    settings = get_settings()
    seed_reference_data(db)
    if include_personas is None:
        include_personas = not settings.is_deployed
    if include_personas:
        if not settings.seed_default_password:
            raise RuntimeError("SEED_DEFAULT_PASSWORD must be set to seed demo personas")
        seed_personas(db, settings.seed_default_password)
        from app.seed_data.b1_cases import seed_b1_cases

        seed_b1_cases(db)
        from app.seed_data.b2_kyc_audit import seed_b2_kyc_audit

        seed_b2_kyc_audit(db)
        from app.seed_data.b3_routing import seed_b3_routing

        seed_b3_routing(db)


def main() -> None:
    from app.database import SessionLocal

    with SessionLocal() as db:
        seed_database(db)
        db.commit()
    print("Seed complete.")


if __name__ == "__main__":
    main()
