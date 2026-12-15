"""HealthService: liveness without a database call; readiness with a DB ping and settings check."""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.exceptions import NotReadyError


class HealthService:
    def __init__(self, db: Session | None = None, settings: Settings | None = None) -> None:
        self.db = db
        self.settings = settings or get_settings()

    def liveness(self) -> dict[str, str]:
        return {"status": "ok"}

    def readiness(self) -> dict[str, str]:
        if self.db is None or not self.settings.database_url or self.settings.bcrypt_rounds < 12:
            raise NotReadyError()
        try:
            self.db.execute(text("SELECT 1"))
        except Exception as exc:  # noqa: BLE001 - never leak internals
            raise NotReadyError() from exc
        return {"status": "ready"}
