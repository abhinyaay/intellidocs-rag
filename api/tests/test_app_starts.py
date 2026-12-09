"""The test that was missing.

Every other test in this suite exercises pure logic — chunking, citations,
embeddings, extraction — and none of them import the application. So the
whole suite passed green while the API died on startup with

    AssertionError: Status code 204 must not have a response body

raised by FastAPI at import time, from a DELETE route that declared 204 and
a return type together. A green suite and a container in a crash loop is the
worst combination available, because it moves the discovery from CI to
whoever cloned the repo.

Importing the app is the test. FastAPI validates every route as the
decorators run, so a route that cannot be built takes the import down with
it, and this module fails at collection.
"""
from __future__ import annotations

import pytest
from fastapi.routing import APIRoute

from app.main import app

EXPECTED = {
    "/health",
    "/ask",
    "/history",
    "/documents",
    "/documents/{document_id}",
    "/documents/{document_id}/page/{page}",
}


def test_the_application_imports_and_mounts_every_route():
    paths = {route.path for route in app.routes if isinstance(route, APIRoute)}
    assert EXPECTED <= paths, f"missing: {EXPECTED - paths}"


@pytest.mark.parametrize(
    "route",
    [r for r in app.routes if isinstance(r, APIRoute)],
    ids=lambda r: f"{sorted(r.methods)[0]} {r.path}",
)
def test_no_route_promises_a_body_it_may_not_send(route: APIRoute):
    """204 and 304 carry no body. FastAPI enforces this at import, but
    asserting it here names the offending route instead of failing the
    whole module with a traceback from inside a decorator."""
    if route.status_code in (204, 304):
        assert route.response_field is None, (
            f"{route.path} returns {route.status_code} and declares a body"
        )
