"""Every endpoint must check who's calling, except the few that can't.

Walks every route in the real app and fails if one has no authentication
dependency. Adding a new endpoint and forgetting to protect it is one of
the most common security bugs there is; this turns it into a failing test.

Run from the backend folder:  python -m pytest -v
"""
from fastapi.routing import APIRoute

from app.main import app, health
from app.routers.auth import login, logout

# Logging in has to work before you're logged in. Logging out only clears a
# cookie, so it's harmless to leave open. Listed by function, not by URL, so
# moving or renaming a path can't quietly widen this list.
PUBLIC = {login, logout, health}


def all_routes(routes):
    """Every API route, including those inside included routers. Newer
    FastAPI versions nest included routers rather than copying their routes
    into app.routes, so look inside anything that holds a router."""
    for route in routes:
        if isinstance(route, APIRoute):
            yield route
        nested = getattr(route, "original_router", None)
        if nested is not None:
            yield from all_routes(nested.routes)


def guards(dependant) -> bool:
    """True if this dependency, or anything it depends on, is an auth check."""
    for dependency in dependant.dependencies:
        if getattr(dependency.call, "is_auth_guard", False) or guards(dependency):
            return True
    return False


ROUTES = list(all_routes(app.routes))


def test_the_walk_finds_the_endpoints():
    # A walk that found nothing would pass the next test vacuously.
    assert len(ROUTES) >= 15


def test_every_endpoint_checks_who_is_calling():
    unprotected = [
        f"{sorted(route.methods)} {route.path}"
        for route in ROUTES
        if route.endpoint not in PUBLIC and not guards(route.dependant)
    ]
    assert unprotected == [], f"These endpoints have no authentication: {unprotected}"


def test_the_public_endpoints_still_exist():
    assert PUBLIC <= {route.endpoint for route in ROUTES}