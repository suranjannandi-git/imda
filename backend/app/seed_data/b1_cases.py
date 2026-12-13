"""B1 demo cases for screens 1-4. Idempotent: each case is created once, keyed by a stable id."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.seed_data.b1_builder import Builder, case_exists, ensure_orgs_and_fields, has_user
from app.seed_data.personas import SUPPLIER_BY_KEY

NW_ADDRESS = "Plot 14, Peenya Industrial Area, Bengaluru 560058"
CERT = "Certificate of incorporation (page 2), read 13 Dec 2026 09:30 UTC"
CHEQUE = "Cancelled cheque image"


def _mdg_evidence(b: Builder, gate_id: object) -> None:
    b.evidence("mdg_duplicate", "mdg_validation_result", "MDG: Duplicate and block check: No duplicate found", 12, gate_id, source_name="MDG")  # type: ignore[arg-type]
    b.evidence("mdg_tax", "mdg_validation_result", "MDG: Tax identifier validation: Returned valid", 12, gate_id, source_name="MDG")  # type: ignore[arg-type]


def _identifiers(b: Builder, sid: object, minute: int = 10) -> None:
    for field, value in (("legal_entity_name", b.org.legal_entity_name), ("tax_identifier", b.org.tax_identifier), ("country_code", b.org.country_code)):
        iid = b.item(f"sub:{field}", field, "supplier_submitted", value, "supplier_entry", "registration submission 1", minute, actor="anita.rao", sid=sid)  # type: ignore[arg-type]
        b.item(f"conf:{field}", field, "supplier_confirmed", value, "supplier_entry", "registration submission 1", minute + 1, satisfies=True,
               supersedes=f"sub:{field}", actor="anita.rao", sid=sid, reason="Confirmed by supplier")  # type: ignore[arg-type]
        del iid


def _proposals(b: Builder, action: object, confirmed: bool, correct_bank: bool) -> None:
    rows = [
        ("address", "registered_address", NW_ADDRESS, "uploaded_document", CERT, None),
        ("incorp", "date_of_incorporation", "04 Mar 2011", "uploaded_document", "Certificate of incorporation (page 1)", None),
        ("btype", "business_type", "Private limited company", "official_source", "Official corporate-registry lookup, 13 Dec 2026 09:31 UTC", "Pre-fill proposal for supplier registration"),
        ("small", "small_business_status", "Small enterprise", "official_source", "Official small-business register lookup, 13 Dec 2026 09:31 UTC", "Pre-fill proposal for supplier registration"),
        ("holder", "bank_account_holder", "Northwind Precision Components Pvt Ltd", "uploaded_document", CHEQUE, None),
        ("bank", "bank_account_number", "XXXXXX4821", "uploaded_document", CHEQUE, None),
    ]
    for name, field, value, stype, source, purpose in rows:
        b.item(name, field, "proposed", value, stype, source, 30, action=action, purpose=purpose)  # type: ignore[arg-type]
        if confirmed and name != "bank":
            b.item(f"{name}:conf", field, "supplier_confirmed", value, stype, source, 35, satisfies=True, supersedes=name, actor="anita.rao",
                   purpose=purpose, reason="Confirmed by supplier")
    if correct_bank:
        b.item("bank:corr", "bank_account_number", "corrected", "XXXXXX4821", "supplier_entry", "Cancelled cheque image, corrected by you at 09:34 UTC",
               34, satisfies=True, supersedes="bank", actor="anita.rao", reason="Digits corrected by supplier")


def seed_registration_screen(db: Session) -> None:
    """Screen 1: Northwind, Submitted, 5 proposed values + bank number corrected, 2 documents, MDG results at 09:12 UTC."""
    if case_exists(db, "nw_reg"):
        return
    b = Builder(db, "nw_reg", "VO-2026-004816", SUPPLIER_BY_KEY["northwind"], "anita.rao")
    b.case("Open", None, None, "Confirm the proposed values", "supplier_user")
    b.correlation("SLP-88230", "MDG-88230", None, "Matched")
    gate = b.gate("Submitted")
    b.participant("meera.iyer", "procurement_coordinator")
    sid = b.submission("anita.rao")
    b.work("supplier_lifecycle", "supplier_lifecycle_sync", "Succeeded", "SLP-88230", sid)
    b.work("mdg_vendor_master", "mdg_validation_request", "Succeeded", "MDG-88230", sid)
    _mdg_evidence(b, gate)
    _identifiers(b, sid)
    action = b.agent("prefill", "prefill", "prefill_proposal", "proposal", "Completed", "6 values proposed from the uploaded documents", 30)
    _proposals(b, action, confirmed=False, correct_bank=True)
    b.upload("Certificate_of_incorporation.pdf", "application/pdf", 182044, gate, "anita.rao")
    b.upload("Cancelled_cheque.jpg", "image/jpeg", 90211, gate, "anita.rao")
    case = str(b.case_id)
    b.audit("case.created", 0, "anita.rao", "system_event", "onboarding_case", case, status="Draft")
    b.audit("registration.submitted", 10, "anita.rao", "system_event", "lifecycle_gate", str(gate), status="Submitted", prior="Draft")
    b.audit("integration.succeeded", 12, None, "integration_event", "integration_work", case, status="Succeeded", actor_type="retained_system")
    b.audit("prefill.proposed", 30, None, "agent_assistance", "agent_action", str(action), status="Completed", agent="prefill")
    b.audit("information.corrected", 34, "anita.rao", "accountable_human_outcome", "information_item", case, status="corrected", prior="proposed")


def seed_held_case(db: Session) -> None:
    """Screens 2-4: Northwind VO-2026-004817, Validation Held on Pending KYC."""
    if case_exists(db, "nw_held"):
        return
    b = Builder(db, "nw_held", "VO-2026-004817", SUPPLIER_BY_KEY["northwind"], "anita.rao")
    text = "Pending KYC: the KYC Agent recorded Pending for the identity check; a Compliance/Risk task is open"
    b.case("Held", "kyc_pending", text, "Compliance/Risk reviewer records a disposition", "compliance_risk_reviewer",
           "compliance_risk: Compliance/Risk queue")
    b.correlation("SLP-88231", None, "ITSM-INC-120934", "Partial")
    gate = b.gate("Validation Held", "kyc_pending", text)
    for login, role in (("meera.iyer", "procurement_coordinator"), ("farah.khan", "finance_tax_reviewer"), ("kiran.shah", "compliance_risk_reviewer")):
        b.participant(login, role)
    sid = b.submission("anita.rao")
    b.work("supplier_lifecycle", "supplier_lifecycle_sync", "Succeeded", "SLP-88231", sid)
    b.work("mdg_vendor_master", "mdg_validation_request", "Succeeded", "MDG-88231", sid)
    _mdg_evidence(b, gate)
    _identifiers(b, sid)
    action = b.agent("prefill", "prefill", "prefill_proposal", "proposal", "Completed", "6 values proposed", 30)
    _proposals(b, action, confirmed=True, correct_bank=True)
    kyc = b.agent("kyc", "kyc", "official_source_check", "check", "Completed", "Official-source check returned Pending", 41, "Pending")
    b.agent("route", "orchestrator", "route_task", "routing_action", "Completed", "Task created; ticket updated", 42)
    b.upload("Certificate_of_incorporation.pdf", "application/pdf", 182044, gate, "anita.rao")
    b.upload("Cancelled_cheque.jpg", "image/jpeg", 90211, gate, "anita.rao")
    b.task("kyc", gate, "compliance_risk_kyc_pending", "compliance_risk", "Review Pending KYC result", "kiran.shah", 41, action_id=kyc)
    b.task("bank", gate, "finance_tax_validation", "finance_tax", "Bank account holder name unreadable on cheque", "farah.khan", 43)
    b.task("correct", gate, "supplier_correction", "supplier", "Supplier correction request", None, 44,
           supplier_text="Please upload a clearer cancelled cheque by 20 Dec 2026.")
    # The audit trail of this case (wireframe 4 evidence table) is seeded by seed_data/b2_kyc_audit.py.


def seed_other_cases(db: Session) -> None:
    if not case_exists(db, "lakshmi"):
        b = Builder(db, "lakshmi", "VO-2026-004809", SUPPLIER_BY_KEY["lakshmi"], "ravi.kulkarni")
        text = "Tax result conflict returned by master-data validation"
        b.case("Held", "tax_conflict", text, "Record disposition", "finance_tax_reviewer", "finance_tax: Finance/tax queue")
        b.correlation("SLP-88209", None, None, "Partial")
        gate = b.gate("Validation Held", "tax_conflict", text)
        b.participant("meera.iyer", "procurement_coordinator")
        sid = b.submission("ravi.kulkarni")
        b.work("supplier_lifecycle", "supplier_lifecycle_sync", "Succeeded", "SLP-88209", sid)
        mdg = b.work("mdg_vendor_master", "mdg_validation_request", "Conflict", None, sid, failure_class="conflict", outcome_summary=text)
        exc = b.exception("tax", "conflict", "conflict", "finance_tax", "Finance/tax reviewer records a disposition", "farah.khan", "mdg_vendor_master", mdg)
        b.task("tax", gate, "finance_tax_validation", "finance_tax", "Tax result conflict: record disposition", "farah.khan", 12, exception_id=exc)
        for field, value in (("legal_entity_name", b.org.legal_entity_name), ("tax_identifier", b.org.tax_identifier), ("country_code", "IN")):
            b.item(f"sub:{field}", field, "supplier_submitted", value, "supplier_entry", "registration submission 1", 10, actor="ravi.kulkarni", sid=sid)
        b.audit("registration.submitted", 10, "ravi.kulkarni", "system_event", "lifecycle_gate", str(gate), status="Submitted", prior="Draft")
    if not case_exists(db, "brightline"):
        b = Builder(db, "brightline", "VO-2026-004802", SUPPLIER_BY_KEY["brightline"], "meera.iyer")
        text = "Tax identifier conflict returned by master-data validation"
        b.case("Held", "tax_conflict", text, "Finance/tax reviewer records a disposition", "finance_tax_reviewer", "finance_tax: Finance/tax queue")
        b.correlation("SLP-88202", None, None, "Partial")
        gate = b.gate("Validation Held", "tax_conflict", text)
        b.participant("meera.iyer", "procurement_coordinator")
        b.participant("farah.khan", "finance_tax_reviewer")
        sid = b.submission("meera.iyer", "TAX-BL-CONFLICT")
        b.work("supplier_lifecycle", "supplier_lifecycle_sync", "Succeeded", "SLP-88202", sid)
        mdg = b.work("mdg_vendor_master", "mdg_validation_request", "Conflict", None, sid, failure_class="conflict", outcome_summary=text)
        exc = b.exception("tax", "conflict", "conflict", "finance_tax", "Finance/tax reviewer records a disposition", "farah.khan", "mdg_vendor_master", mdg)
        b.task("tax", gate, "finance_tax_validation", "finance_tax", "Record disposition on the tax identifier conflict", "farah.khan", 12, exception_id=exc)
        b.task("corr", gate, "supplier_correction", "supplier", "Supplier correction request: resubmit the document", None, 13,
               supplier_text="Please upload the corrected document.")
        b.audit("registration.held", 12, None, "system_event", "lifecycle_gate", str(gate), status="Validation Held", prior="Submitted")
    if not case_exists(db, "harbor"):
        b = Builder(db, "harbor", "VO-2026-004795", SUPPLIER_BY_KEY["harbor"], "meera.iyer")
        text = "Master-data check unavailable: the MDG request timed out and was not retried"
        b.case("Held", "source_unavailable", text, "Reconcile and run manual fallback", "system_owner", "system_owner: MDG integration owner")
        b.correlation("SLP-88197", None, "ITSM-INC-120911", "Partial")
        gate = b.gate("Validation Held", "source_unavailable", text)
        b.participant("meera.iyer", "procurement_coordinator")
        b.participant("sana.owner", "system_owner")
        sid = b.submission("meera.iyer")
        b.work("supplier_lifecycle", "supplier_lifecycle_sync", "Succeeded", "SLP-88197", sid)
        mdg = b.work("mdg_vendor_master", "mdg_validation_request", "Manual Fallback", None, sid, failure_class="dependency",
                     outcome_summary="Timeout at mdg_vendor_master: ambiguous call not retried", is_idempotent=False,
                     manual_fallback_status="Active")
        b.exception("mdg", "timeout", "dependency", "system_owner", "MDG integration owner reconciles; manual fallback by Vendor Master Operations",
                    "sana.owner", "mdg_vendor_master", mdg)
        b.audit("registration.held", 8, None, "system_event", "lifecycle_gate", str(gate), status="Validation Held", prior="Submitted")


def seed_b1_cases(db: Session) -> None:
    if not has_user(db, "meera.iyer"):
        return  # personas are not seeded (deployed environment)
    ensure_orgs_and_fields(db)
    seed_registration_screen(db)
    seed_held_case(db)
    seed_other_cases(db)
    db.flush()
