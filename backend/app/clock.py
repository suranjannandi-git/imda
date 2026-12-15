"""UTC clock helper shared by every layer (neutral module, no app imports)."""

from __future__ import annotations

import datetime as dt


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.UTC)
