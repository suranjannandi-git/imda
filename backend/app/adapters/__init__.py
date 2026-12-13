"""External-system adapters. Only this package may import the HTTP client."""

from app.adapters.base import AdapterEvidence, BaseAdapter

__all__ = ["AdapterEvidence", "BaseAdapter"]
