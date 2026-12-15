"""Single source of truth for demo personas and supplier organisations (login hints, README and tests read this)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

# The password for every persona is Settings.seed_default_password (SEED_DEFAULT_PASSWORD in dev.env).
_NS = uuid.UUID("5b0a1d2e-7c3f-4e8a-9a41-0d6f2c1b7e90")


def stable_id(name: str) -> uuid.UUID:
    return uuid.uuid5(_NS, name)


@dataclass(frozen=True)
class SupplierOrgSeed:
    key: str
    supplier_reference: str
    legal_entity_name: str
    tax_identifier: str
    country_code: str

    @property
    def supplier_org_id(self) -> uuid.UUID:
        return stable_id(f"supplier:{self.key}")


@dataclass(frozen=True)
class PersonaSeed:
    login_name: str
    display_name: str
    user_type: str
    base_role: str
    supplier_key: str | None = None

    @property
    def user_id(self) -> uuid.UUID:
        return stable_id(f"user:{self.login_name}")


SUPPLIERS: list[SupplierOrgSeed] = [
    SupplierOrgSeed("northwind", "SUP-NORTHWIND", "Northwind Precision Components Pvt Ltd", "TAX-NW-0001", "IN"),
    SupplierOrgSeed("lakshmi", "SUP-LAKSHMI", "Lakshmi Packaging Works", "TAX-LP-0002", "IN"),
]

PERSONAS: list[PersonaSeed] = [
    PersonaSeed("anita.rao", "Anita Rao", "supplier", "supplier_user", "northwind"),
    PersonaSeed("ravi.kulkarni", "Ravi Kulkarni", "supplier", "supplier_user", "lakshmi"),
    PersonaSeed("meera.iyer", "Meera Iyer", "staff", "procurement_coordinator"),
    PersonaSeed("farah.khan", "Farah Khan", "staff", "finance_tax_reviewer"),
    PersonaSeed("kiran.shah", "Kiran Shah", "staff", "compliance_risk_reviewer"),
    PersonaSeed("rahul.menon", "Rahul Menon", "staff", "operations_user"),
    PersonaSeed("sana.owner", "Sana Owner", "staff", "system_owner"),
    PersonaSeed("arjun.audit", "Arjun Audit", "staff", "audit_reviewer"),
    PersonaSeed("admin", "Portal Administrator", "staff", "administrator"),
]

PERSONA_BY_LOGIN: dict[str, PersonaSeed] = {p.login_name: p for p in PERSONAS}
SUPPLIER_BY_KEY: dict[str, SupplierOrgSeed] = {s.key: s for s in SUPPLIERS}
