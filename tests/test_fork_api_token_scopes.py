"""Fork: every scoped route the Argos hub uses must be in the token manifest.

The auth middleware denies a bearer token on any route the manifest does not
list, so a missing entry breaks Argos without an error at startup.
"""
import re
from pathlib import Path

import pytest

from src.api_token_capabilities import ALL_API_TOKEN_SCOPES, authorize_api_token_route

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("method,path,scope", [
    ("GET", "/api/codex/gallery", "gallery:read"),
    ("GET", "/api/codex/tasks", "tasks:read"),
    ("POST", "/api/codex/tasks/t1/run", "tasks:run"),
    ("GET", "/api/codex/skills", "skills:read"),
    ("POST", "/api/codex/cookbook/presets/delete", "cookbook:launch"),
])
def test_fork_route_needs_exactly_its_scope(method, path, scope):
    assert authorize_api_token_route(method, path, [scope]).allowed
    assert not authorize_api_token_route(method, path, ["chat"]).allowed


def test_scopes_offered_by_the_token_panel_all_exist():
    panel = (ROOT / "static/js/settings/adminTokens.js").read_text(encoding="utf-8")
    offered = set(re.findall(r"key: '([a-z]+:[a-z]+)'", panel))
    assert offered and offered <= ALL_API_TOKEN_SCOPES
