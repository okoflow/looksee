import ast
import re
from pathlib import Path

import pytest
from fastapi.routing import APIRoute, APIWebSocketRoute, iter_route_contexts

from api.entrypoints.http.dependencies import get_current_user
from api.entrypoints.http.routers import auth, health
from api.main import app

ROOT = Path(__file__).resolve().parents[3]
API = ROOT / "apps/api/src/api"
CORE_MODULES = (
    "auth",
    "camera_policy",
    "deliveries",
    "entitlements",
    "errors",
    "events",
    "execution",
    "frame_processing",
    "media",
    "model_library",
    "rate_limits",
    "retention",
    "workflow_validation",
)
PROTECTED_FILES = (
    *API.joinpath("domain").rglob("*.py"),
    *(API / "application" / f"{module}.py" for module in CORE_MODULES),
    *ROOT.joinpath("apps/inference/src/inference/application").rglob("*.py"),
)
OUTER_DEPENDENCIES = (
    "api.adapters",
    "api.entrypoints",
    "api.config",
    "api.main",
    "api.bootstrap",
    "inference.adapters",
    "inference.entrypoints",
    "inference.config",
    "sqlalchemy",
    "fastapi",
    "faststream",
    "redis",
    "httpx",
)


@pytest.mark.parametrize("path", PROTECTED_FILES, ids=lambda path: str(path.relative_to(ROOT)))
def test_domain_and_application_core_do_not_import_infrastructure(path):
    tree = ast.parse(path.read_text())
    imports = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imports.append(node.module)

    violations = [
        module
        for module in imports
        if any(module == outer or module.startswith(f"{outer}.") for outer in OUTER_DEPENDENCIES)
    ]

    assert violations == []


EE_IMPORTERS = (
    API / "domain/workflow/extensions.py",
    API / "application/entitlements.py",
)
OPEN_SOURCE_FILES = (
    *ROOT.joinpath("apps/api/src").rglob("*.py"),
    *ROOT.joinpath("apps/inference/src").rglob("*.py"),
    *ROOT.joinpath("packages/shared/src").rglob("*.py"),
)


def _imported_modules(path):
    tree = ast.parse(path.read_text())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            yield node.module


def test_only_the_edition_seams_import_ee():
    importers = {
        path.relative_to(ROOT)
        for path in OPEN_SOURCE_FILES
        if any(module == "ee" or module.startswith("ee.") for module in _imported_modules(path))
    }

    assert importers == {path.relative_to(ROOT) for path in EE_IMPORTERS}


PUBLIC_ROUTERS = (auth.router, health.router)
SELF_AUTHENTICATED_ROUTES = {
    # MediaMTX calls it with the media token the API issued; no browser session is involved.
    "/internal/media/auth",
    # A WebSocket handshake cannot use the HTTP dependency; the handler checks the session cookie.
    "/ws/cameras/{camera_id}",
}


def _requires(dependant, call):
    return any(
        dependency.call is call or _requires(dependency, call)
        for dependency in dependant.dependencies
    )


def test_every_route_outside_auth_and_health_requires_a_session():
    public = [route for router in PUBLIC_ROUTERS for route in router.routes]
    routes = [
        context
        for context in iter_route_contexts(app.routes)
        if isinstance(context.original_route, APIRoute | APIWebSocketRoute)
        and context.original_route not in public
    ]

    unprotected = {
        context.path for context in routes if not _requires(context.dependant, get_current_user)
    }

    assert unprotected == SELF_AUTHENTICATED_ROUTES


COMPOSE_FILES = (ROOT / "compose.yaml", ROOT / "compose.native.yaml")
SETTINGS_FILES = (API / "config.py", ROOT / "apps/inference/src/inference/config.py")
# Read by Docker Compose itself rather than interpolated or passed to a service.
COMPOSE_BUILTINS = {"COMPOSE_PROJECT_NAME"}
COMPOSE_VARIABLE = re.compile(r"\$\{(?P<name>[A-Z0-9_]+)(?P<modifier>:?[-?+])?")


def _example_keys():
    lines = ROOT.joinpath(".env.example").read_text().splitlines()

    return {line.split("=", 1)[0] for line in lines if re.match(r"[A-Z0-9_]+=", line)}


def _compose_variables():
    for path in COMPOSE_FILES:
        for match in COMPOSE_VARIABLE.finditer(path.read_text()):
            yield match["name"], match["modifier"]


def _settings_variables():
    for path in SETTINGS_FILES:
        settings = next(
            node
            for node in ast.walk(ast.parse(path.read_text()))
            if isinstance(node, ast.ClassDef) and node.name == "Settings"
        )
        for node in settings.body:
            if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                yield node.target.id.upper()


def test_env_example_lists_every_variable_compose_requires():
    required = {
        name for name, modifier in _compose_variables() if modifier is None or "?" in modifier
    }

    assert required - _example_keys() == set()


def test_every_env_example_key_reaches_compose_or_a_service():
    consumed = {name for name, _ in _compose_variables()} | set(_settings_variables())

    assert _example_keys() - consumed - COMPOSE_BUILTINS == set()
