"""Import-contract check (LLD 14.0): lower layers never import higher ones; HTTP client only in adapters."""

from __future__ import annotations

import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
ALLOWED_HTTP_CLIENTS = {"httpx", "requests", "urllib3", "aiohttp"}


def _imports(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text())):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            found.add(node.module)
    return found


def _modules(package: str) -> list[Path]:
    return sorted((APP / package).rglob("*.py"))


def _violations(package: str, forbidden_prefixes: tuple[str, ...]) -> list[str]:
    bad = []
    for path in _modules(package):
        for imported in _imports(path):
            if imported.startswith(forbidden_prefixes):
                bad.append(f"{path.relative_to(APP)} imports {imported}")
    return bad


def test_models_import_no_higher_layer() -> None:
    forbidden = ("app.schemas", "app.routers", "app.services", "app.adapters", "app.repositories", "app.middleware")
    assert _violations("models", forbidden) == []


def test_repositories_import_no_service_router_or_schema() -> None:
    assert _violations("repositories", ("app.services", "app.routers", "app.schemas", "app.adapters")) == []


def test_services_have_no_http_types() -> None:
    assert _violations("services", ("fastapi", "starlette", "app.routers")) == []


def test_routers_do_not_touch_repositories_or_models() -> None:
    assert _violations("routers", ("app.repositories", "app.models")) == []


def test_schemas_import_no_orm_or_service() -> None:
    assert _violations("schemas", ("app.models", "app.repositories", "app.services", "app.routers")) == []


def test_http_client_only_in_adapters() -> None:
    bad = []
    for path in APP.rglob("*.py"):
        if "adapters" in path.relative_to(APP).parts:
            continue
        bad += [f"{path.relative_to(APP)} imports {i}" for i in _imports(path) if i.split(".")[0] in ALLOWED_HTTP_CLIENTS]
    assert bad == []


def test_adapters_import_no_domain_layers() -> None:
    assert _violations("adapters", ("app.services", "app.routers", "app.repositories", "app.models")) == []


def test_no_postgres_dialect_import_in_app_or_migrations() -> None:
    root = APP.parent
    bad = []
    for path in list(APP.rglob("*.py")) + list((root / "alembic").rglob("*.py")):
        bad += [f"{path.name}: {i}" for i in _imports(path) if i.startswith("sqlalchemy.dialects.postgresql")]
    assert bad == []


def test_no_create_all_outside_tests() -> None:
    root = APP.parent
    offenders = [
        str(p.relative_to(root))
        for p in list(APP.rglob("*.py")) + list((root / "alembic").rglob("*.py"))
        if "create_all(" in p.read_text()
    ]
    assert offenders == []


def test_no_async_engine_or_forbidden_libs() -> None:
    forbidden = ("passlib", "jose", "asyncpg", "sqlalchemy.ext.asyncio")
    bad = []
    for path in APP.rglob("*.py"):
        bad += [f"{path.name}: {i}" for i in _imports(path) if i.startswith(forbidden)]
    assert bad == []
