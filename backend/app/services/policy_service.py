"""Policy lookups. Open decisions return a documented safe behaviour, never an invented value."""

from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.models import PolicyReference, RegistrationFieldDefinition, SupplierMessageTemplate
from app.repositories.policy_repository import PolicyRepository
from app.repositories.registration_repository import RegistrationRepository
from app.schemas.auth_schemas import CurrentUser
from app.services.authorization_service import AuthorizationService

OPEN = "Open Decision"
STAFF_ROLES = frozenset({
    "procurement_coordinator", "finance_tax_reviewer", "compliance_risk_reviewer", "operations_user", "system_owner", "audit_reviewer",
})
POLICY_READERS = frozenset({"system_owner", "administrator", "audit_reviewer"})

# Safe behaviour applied while a decision is open (schema document / LLD 7.2).
SAFE_BEHAVIOUR: dict[str, str] = {
    "auth.session_inactivity_timeout": "use the configured local default",
    "auth.session_absolute_lifetime": "use the configured local default",
    "integration.retry_parameters": "single attempt, no retry",
    "integration.timeouts": "use the configured adapter timeout",
    "kyc.source_permissions": "no official source is queried; route to source fallback",
    "notification.channel_consent": "portal_inbox only; other channels suppressed",
    "notification.channel_preference": "portal_inbox only",
    "retention.audit_events": "no automated deletion",
}

_RATE_RE = re.compile(r"(\d+)\s+failed attempts?\s+per\s+rolling\s+(\d+)\s+minutes?", re.IGNORECASE)


@dataclass(frozen=True)
class PolicyView:
    policy_key: str
    value_status: str
    value_text: str | None
    is_open: bool
    safe_behaviour: str | None


class PolicyService:
    def __init__(self, db: Session, settings: Settings | None = None) -> None:
        self.repo = PolicyRepository(db)
        self.settings = settings or get_settings()

    def get(self, policy_key: str) -> PolicyView | None:
        row = self.repo.get(policy_key)
        if row is None:
            return None
        is_open = row.value_status == OPEN or row.value_text is None
        return PolicyView(
            policy_key=row.policy_key,
            value_status=row.value_status,
            value_text=row.value_text,
            is_open=is_open,
            safe_behaviour=SAFE_BEHAVIOUR.get(row.policy_key) if is_open else None,
        )

    # ------------------------------------------------------------------ reference-data endpoints
    def registration_fields(self) -> list[RegistrationFieldDefinition]:
        return RegistrationRepository(self.repo.db).field_definitions()

    def message_templates(self, user: CurrentUser) -> list[SupplierMessageTemplate]:
        AuthorizationService(self.repo.db).require_role(user, STAFF_ROLES)
        return self.repo.templates()

    def policy_page(self, user: CurrentUser, domain: str | None, limit: int, offset: int) -> tuple[list[PolicyReference], int]:
        AuthorizationService(self.repo.db).require_role(user, POLICY_READERS)
        return self.repo.list_page(domain, limit, offset)

    def source_permissions_open(self) -> bool:
        view = self.get("kyc.source_permissions")
        return view is None or view.is_open

    def login_rate_limit(self) -> tuple[int, int]:
        """(max failures, window seconds) from policy `auth.login_rate_limit`, else settings."""
        view = self.get("auth.login_rate_limit")
        if view is not None and not view.is_open and view.value_text:
            match = _RATE_RE.search(view.value_text)
            if match:
                return int(match.group(1)), int(match.group(2)) * 60
        return self.settings.login_max_failures, self.settings.login_window_seconds

    def _seconds(self, key: str, default: int) -> int:
        view = self.get(key)
        if view is not None and not view.is_open and view.value_text and view.value_text.strip().isdigit():
            return int(view.value_text.strip())
        return default

    def session_absolute_lifetime_seconds(self) -> int:
        return self._seconds("auth.session_absolute_lifetime", self.settings.session_absolute_lifetime_seconds)

    def session_inactivity_timeout_seconds(self) -> int:
        return self._seconds("auth.session_inactivity_timeout", self.settings.session_inactivity_timeout_seconds)

    def inactivity_policy_value(self) -> int | None:
        """Value for TokenResponse: null while the decision is open."""
        view = self.get("auth.session_inactivity_timeout")
        if view is None or view.is_open:
            return None
        return self.session_inactivity_timeout_seconds()
