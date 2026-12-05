"""Every mounted route is either declared public or guarded in its signature.

The compiler cannot check this in Python, so this test does: a new route without
``CurrentDevice`` or ``RequireAdmin`` fails here.
"""

from __future__ import annotations

from fastapi.routing import APIRoute

from app.api.deps import current_device, require_admin
from app.api.public import PUBLIC_PATHS
from tests.api.conftest import make_client


def mounted(app):
    """(path, methods, dependant) of every route. FastAPI >= 0.16x wraps included routers
    in ``_IncludedRouter``; older versions list ``APIRoute`` objects directly."""
    for route in app.routes:
        if isinstance(route, APIRoute):
            yield route.path, route.methods, route.dependant
        elif hasattr(route, "effective_route_contexts"):
            for ctx in route.effective_route_contexts():
                yield ctx.path, ctx.methods, ctx.dependant


def _calls(dependant):
    for dep in dependant.dependencies:
        yield dep.call
        yield from _calls(dep)


def test_every_route_is_public_or_guarded():
    app = make_client().app
    routes = list(mounted(app))
    assert len(routes) >= 8  # never pass on an empty list
    unguarded = [
        f"{sorted(methods)} {path}"
        for path, methods, dependant in routes
        if path not in PUBLIC_PATHS
        and not set(_calls(dependant)) & {current_device, require_admin}
    ]
    assert unguarded == []


def test_public_paths_are_exactly_the_mounted_public_routes():
    app = make_client().app
    paths = {path for path, _, _ in mounted(app)}
    assert PUBLIC_PATHS <= paths


def test_openapi_is_hidden_outside_dev():
    client = make_client(env="test")
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/docs").status_code == 404
    assert make_client(env="dev").get("/openapi.json").status_code == 200
