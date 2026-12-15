"""UserService: administrator creates portal accounts (bcrypt, audited)."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.exceptions import DuplicateError, ValidationFailedError
from app.models import UserAccount
from app.repositories.case_repository import CaseRepository
from app.repositories.user_repository import UserRepository
from app.schemas.audit_schemas import AuditEventIn
from app.schemas.auth_schemas import CurrentUser
from app.schemas.user_schemas import UserAccountCreate
from app.security import hash_password
from app.services.audit_service import AuditService
from app.services.authorization_service import AuthorizationService


class UserService:
    def __init__(self, db: Session) -> None:
        self.db = db
        self.users = UserRepository(db)
        self.cases = CaseRepository(db)
        self.audit = AuditService(db)
        self.authz = AuthorizationService(db)

    def create(self, actor: CurrentUser, body: UserAccountCreate) -> UserAccount:
        self.authz.require_action(actor, "user.create")
        login = body.login_name.strip().lower()
        if body.user_type == "supplier":
            if body.base_role != "supplier_user" or body.supplier_org_id is None:
                raise ValidationFailedError("A supplier user needs base_role supplier_user and a supplier_org_id")
            if self.cases.find_org(body.supplier_org_id) is None:
                raise ValidationFailedError("supplier_org_id does not exist")
        elif body.base_role == "supplier_user" or body.supplier_org_id is not None:
            raise ValidationFailedError("A staff user needs a staff role and no supplier_org_id")
        if self.users.get_by_login_name(login) is not None:
            raise DuplicateError("A user with this login name already exists")
        user = self.users.add(UserAccount(
            login_name=login, password_hash=hash_password(body.password), display_name=body.display_name,
            user_type=body.user_type, base_role=body.base_role, supplier_org_id=body.supplier_org_id,
        ))
        self.audit.record(AuditEventIn(
            event_type="user.created", entity_type="user_account", entity_id=str(user.user_id), actor_type="user",
            actor_user_id=actor.user_id, outcome_class="accountable_human_outcome", resulting_status=body.base_role,
            correlation_id=actor.correlation_id,
        ))
        self.db.commit()
        return user
