"""Retained-system adapters with deterministic local doubles.

Trigger identifiers in the request make the doubles deterministic:
  tax_identifier / evidence name containing CONFLICT  -> conflict result
  containing DUPLICATE -> duplicate block, IDENTITY -> identity conflict, TIMEOUT -> dependency timeout.
No adapter exposes a vendor-code operation.
"""

from __future__ import annotations

import datetime as dt
from typing import Any

import httpx

from app.adapters.base import AdapterEvidence, BaseAdapter
from app.clock import utcnow


def _evidence(started: dt.datetime, reference: str | None, summary: str, failure: str | None = None,
              payload: dict[str, Any] | None = None) -> AdapterEvidence:
    return AdapterEvidence(external_reference=reference, outcome_summary=summary, requested_at=started,
                           responded_at=utcnow(), failure_class=failure, payload=payload)


class _HttpMixin:
    """Used only when ADAPTER_MODE=http. Credentials come from the environment reference, never from code."""

    settings: Any
    path: str = ""
    base_url_attr: str = ""
    credential_attr: str = ""

    def _post(self, request: dict[str, Any], started: dt.datetime) -> AdapterEvidence:
        import os

        base = getattr(self.settings, self.base_url_attr)
        token = os.environ.get(getattr(self.settings, self.credential_attr) or "", "")
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        headers["X-Correlation-ID"] = str(request.get("correlation_id", ""))
        response = httpx.post(f"{base.rstrip('/')}{self.path}", json=request, headers=headers, timeout=self.settings.adapter_timeout_seconds)
        if response.status_code == 409:
            return _evidence(started, None, "conflicting result", "conflict", response.json() if response.content else None)
        if response.status_code >= 500:
            return _evidence(started, None, f"unavailable ({response.status_code})", "dependency")
        if response.status_code >= 400:
            return _evidence(started, None, f"rejected ({response.status_code})", "validation")
        body = response.json() if response.content else {}
        return _evidence(started, body.get("reference"), body.get("summary", "ok"), None, body)


class SupplierLifecycleAdapter(_HttpMixin, BaseAdapter):
    boundary_type = "supplier_lifecycle"
    path = "/registrations"
    base_url_attr = "supplier_lifecycle_base_url"
    credential_attr = "supplier_lifecycle_credential_ref"

    def _execute(self, request: dict[str, Any], started: dt.datetime) -> AdapterEvidence:
        if self.settings.adapter_mode == "http":
            return self._post(request, started)
        if "TIMEOUT" in str(request.get("tax_identifier", "")).upper():
            raise TimeoutError("simulated supplier lifecycle timeout")
        reference = f"SLP-{request.get('supplier_reference', 'X')}"
        return _evidence(started, reference, "Supplier Lifecycle record synchronised")


class MdgAdapter(_HttpMixin, BaseAdapter):
    """Master-data validation only (duplicate/block and tax). It has no vendor-code method."""

    boundary_type = "mdg_vendor_master"
    path = "/validations"
    base_url_attr = "mdg_base_url"
    credential_attr = "mdg_credential_ref"

    def _execute(self, request: dict[str, Any], started: dt.datetime) -> AdapterEvidence:
        if self.settings.adapter_mode == "http":
            return self._post(request, started)
        tax = str(request.get("tax_identifier", "")).upper()
        if "TIMEOUT" in tax:
            raise TimeoutError("simulated MDG timeout")
        if "DUPLICATE" in tax:
            return _evidence(started, None, "Duplicate or block found", "conflict", {"conflict": "duplicate_block"})
        if "IDENTITY" in tax:
            return _evidence(started, None, "Identity conflict", "conflict", {"conflict": "identity_conflict"})
        if "CONFLICT" in tax:
            return _evidence(started, None, "Tax identifier conflict", "conflict", {"conflict": "tax_conflict"})
        return _evidence(started, f"MDG-{request.get('supplier_reference', 'X')}", "Duplicate check: No duplicate found; tax: Returned valid",
                         None, {"duplicate": "No duplicate found", "tax": "Returned valid"})


class OfficialSourcesAdapter(_HttpMixin, BaseAdapter):
    boundary_type = "official_sources"
    path = "/lookups"
    base_url_attr = "official_sources_base_url"
    credential_attr = "official_sources_credential_ref"

    def _execute(self, request: dict[str, Any], started: dt.datetime) -> AdapterEvidence:
        if self.settings.adapter_mode == "http":
            return self._post(request, started)
        if request.get("operation") == "kyc_check":
            return self._kyc(request, started)
        name = str(request.get("document_name", "")).upper()
        if "TIMEOUT" in name:
            raise TimeoutError("simulated official source timeout")
        if "CONFLICT" in name:
            return _evidence(started, None, "Sources disagree", "conflict")
        proposals = [
            {"field_key": "registered_address", "value": "Plot 14, Peenya Industrial Area, Bengaluru 560058", "source": "document"},
            {"field_key": "business_type", "value": "Private limited company", "source": "official"},
        ]
        return _evidence(started, "OSR-1", "2 values read", None, {"proposals": proposals})

    def _kyc(self, request: dict[str, Any], started: dt.datetime) -> AdapterEvidence:
        """KYC double. Markers in the legal entity name or tax identifier pick the result:
        KYC-PENDING, KYC-RESUBMIT, KYC-UNAVAILABLE (timeout), KYC-CONFLICT, KYC-LOWCONF; anything else returns Approve."""
        text = f"{request.get('legal_entity_name', '')} {request.get('tax_identifier', '')}".upper()
        if "KYC-UNAVAILABLE" in text:
            raise TimeoutError("simulated official source timeout")
        if "KYC-CONFLICT" in text:
            return _evidence(started, None, "Official sources disagree", "conflict")
        if "KYC-LOWCONF" in text:
            return _evidence(started, "OSK-LC", "Match found with low confidence", None, {"outcome": "Approve", "confidence": "Low"})
        if "KYC-PENDING" in text:
            return _evidence(started, "OSK-P", "Identity source has not answered yet", None, {"outcome": "Pending"})
        if "KYC-RESUBMIT" in text:
            return _evidence(started, "OSK-R", "Submitted details do not match the source", None, {"outcome": "Resubmit"})
        return _evidence(started, "OSK-A", "Identity details match the official source", None, {"outcome": "Approve"})


class ItsmAdapter(_HttpMixin, BaseAdapter):
    """ITSM ticket coordination. The double derives a stable ticket reference from the case reference.

    Markers in `update_summary`: ITSM-TIMEOUT (dependency timeout), ITSM-CONFLICT (conflicting result),
    ITSM-CLOSED (ticket state Closed). A ticket state is status information only.
    """

    boundary_type = "itsm"
    path = "/tickets"
    base_url_attr = "itsm_base_url"
    credential_attr = "itsm_credential_ref"

    def _execute(self, request: dict[str, Any], started: dt.datetime) -> AdapterEvidence:
        if self.settings.adapter_mode == "http":
            return self._post(request, started)
        summary = str(request.get("update_summary", "")).upper()
        if "ITSM-TIMEOUT" in summary:
            raise TimeoutError("simulated ITSM timeout")
        if "ITSM-CONFLICT" in summary:
            return _evidence(started, None, "ITSM returned a conflicting ticket", "conflict")
        existing = request.get("ticket_reference")
        digits = "".join(ch for ch in str(request.get("case_reference", "")) if ch.isdigit())[-6:] or "000000"
        prefix = "ITSM-RSK" if request.get("ticket_kind") == "risk" else "ITSM-INC"
        reference = str(existing) if existing else f"{prefix}-{digits}"
        state = "Closed" if "ITSM-CLOSED" in summary else ("In Progress" if existing else "Open")
        return _evidence(started, reference, f"Ticket {reference} {state}", None, {"ticket_state": state})


class NotificationAdapter(_HttpMixin, BaseAdapter):
    """Notification provider. The double fails every SMS (trigger for the delivery-failure path) and delivers other channels."""

    boundary_type = "notification_provider"
    path = "/notices"
    base_url_attr = "notification_base_url"
    credential_attr = "notification_credential_ref"

    def _execute(self, request: dict[str, Any], started: dt.datetime) -> AdapterEvidence:
        if self.settings.adapter_mode == "http":
            return self._post(request, started)
        channel = request.get("channel")
        if channel == "sms":
            return _evidence(started, None, "SMS not delivered: provider rejected the message", "dependency")
        return _evidence(started, f"NTF-{str(request.get('delivery_id', 'X'))[:8].upper()}", f"Notice delivered on {channel}", None,
                         {"delivered": True})
