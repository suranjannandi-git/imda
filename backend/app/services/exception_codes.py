"""Conflict routing table (single place): hold reason -> (exception queue, review type, task route, required action)."""

from __future__ import annotations

CONFLICT_ROUTES: dict[str, tuple[str, str, str, str]] = {
    "tax_conflict": ("finance_tax", "finance_tax_validation", "finance_tax", "Finance/tax reviewer records a disposition on the tax identifier conflict"),
    "duplicate_block": ("finance_tax", "finance_tax_validation", "finance_tax", "Finance/tax reviewer records a disposition on the duplicate or block result"),
    "bank_discrepancy": ("finance_tax", "finance_tax_validation", "finance_tax", "Finance/tax reviewer records a disposition on the bank discrepancy"),
    "identity_conflict": ("procurement_operations", "reconciliation_followup", "procurement_operations", "Procurement operations reconciles the identity conflict with the retained system"),
    "source_conflict": ("procurement_operations", "reconciliation_followup", "procurement_operations", "Procurement operations reconciles the conflicting source results"),
}
