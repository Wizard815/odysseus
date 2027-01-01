"""The router gets a registered endpoint's credentials only when it lives at that endpoint's address."""
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

import core.database as database
from src import endpoint_resolver, spec_router


@pytest.fixture
def argos(monkeypatch):
    row = SimpleNamespace(base_url="http://argos:8080/v1")
    query = SimpleNamespace(filter=lambda *a: SimpleNamespace(all=lambda: [row]))

    @contextmanager
    def session():
        yield SimpleNamespace(query=lambda model: query)

    monkeypatch.setattr(database, "SessionLocal", session)
    monkeypatch.setattr(endpoint_resolver, "resolve_endpoint_runtime", lambda ep: (ep.base_url, "k"))


@pytest.mark.parametrize("url, key", [
    ("http://argos:8080/upstream/ajax-router", "Bearer k"),
    ("http://argos:8765", None),
    ("https://argos:8080/upstream/ajax-router", None),
    ("http://127.0.0.1:8765", None),
])
def test_credentials_follow_the_address(argos, url, key):
    assert spec_router.router_headers(url).get("Authorization") == key


def test_database_error_sends_no_credentials(monkeypatch):
    def broken():
        raise RuntimeError("no database")

    monkeypatch.setattr(database, "SessionLocal", broken)
    assert spec_router.router_headers("http://argos:8080") == {"content-type": "application/json"}
