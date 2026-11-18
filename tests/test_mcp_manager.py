import asyncio
from unittest.mock import patch

from src.mcp_manager import _format_mcp_connection_error, McpManager


def test_playwright_mcp_connection_error_includes_install_hint():
    msg = _format_mcp_connection_error(
        "Browser (Playwright)",
        "npx",
        ["-y", "@playwright/mcp@latest", "--headless"],
        RuntimeError("package not found"),
    )

    assert "package not found" in msg
    assert "Browser MCP could not start" in msg
    assert "npx -y @playwright/mcp@latest --version" in msg
    assert "restart Odysseus" in msg


def test_generic_mcp_connection_error_preserves_original_error():
    msg = _format_mcp_connection_error(
        "Custom MCP",
        "python",
        ["server.py"],
        RuntimeError("boom"),
    )

    assert msg == "boom"


def test_http_transport_routes_to_start_http_connect():
    mgr = McpManager()

    # connect_server passes headers= through; a fake without it turns a routing
    # assertion into a TypeError swallowed by connect_server's except block.
    async def fake_start(server_id, name, url, headers=None):
        return "ROUTED"

    with patch.object(McpManager, "_start_http_connect", side_effect=fake_start) as m:
        result = asyncio.run(mgr.connect_server("id1", "n", "http", url="https://x/mcp"))
    assert result == "ROUTED"
    m.assert_called_once()


def _mgr_with_schema(schema):
    mgr = McpManager()
    mgr._tools["srv"] = [{"name": "find_entities", "input_schema": schema}]
    return mgr


_SEARCH_SCHEMA = {
    "type": "object",
    "properties": {"search_term": {"type": "string"}, "page": {"type": "integer"}},
    "required": ["search_term"],
}


def test_missing_required_argument_is_rejected_with_the_valid_names():
    err = _mgr_with_schema(_SEARCH_SCHEMA)._validate_tool_args("srv", "find_entities", {})

    assert err is not None
    assert "search_term" in err
    assert "missing required" in err


def test_hallucinated_argument_name_reports_both_problems_at_once():
    """The known failure: a generic `query` where the server wants `search_term`.

    This arrives as one unknown arg AND one missing required arg. Reporting only
    the first would cost a second round, so both must appear together.
    """
    err = _mgr_with_schema(_SEARCH_SCHEMA)._validate_tool_args(
        "srv", "find_entities", {"query": "dragons"}
    )

    assert err is not None
    assert "unknown argument(s): query" in err
    assert "missing required argument(s): search_term" in err


def test_valid_arguments_pass():
    mgr = _mgr_with_schema(_SEARCH_SCHEMA)

    assert mgr._validate_tool_args("srv", "find_entities", {"search_term": "x"}) is None
    assert mgr._validate_tool_args("srv", "find_entities", {"search_term": "x", "page": 2}) is None


def test_schema_without_properties_is_not_second_guessed():
    """No declared inputs means the server alone can judge them."""
    mgr = _mgr_with_schema({"type": "object", "properties": {}})

    assert mgr._validate_tool_args("srv", "find_entities", {"anything": 1}) is None


def test_additional_properties_true_allows_extras():
    mgr = _mgr_with_schema({**_SEARCH_SCHEMA, "additionalProperties": True})

    assert mgr._validate_tool_args("srv", "find_entities", {"search_term": "x", "extra": 1}) is None


def test_injected_host_context_args_are_not_unknown():
    """tool_execution injects `_odysseus_owner` / `_odysseus_session_id` into
    built-in email and generate_image calls; rejecting them blocked every such
    call before it reached the server."""
    mgr = _mgr_with_schema(_SEARCH_SCHEMA)

    assert mgr._validate_tool_args(
        "srv", "find_entities",
        {"search_term": "x", "_odysseus_owner": "alice", "_odysseus_session_id": "s1"},
    ) is None
    # still a real check for everything else
    err = mgr._validate_tool_args("srv", "find_entities", {"_odysseus_owner": "alice", "query": "x"})
    assert "unknown argument(s): query" in err
    assert "_odysseus_owner" not in err


def test_unknown_tool_is_left_to_the_server():
    mgr = _mgr_with_schema(_SEARCH_SCHEMA)

    assert mgr._validate_tool_args("srv", "some_new_tool", {"whatever": 1}) is None


def _patch_http_transport(monkeypatch, initialize):
    """Fake the Streamable HTTP transport and record, for each close, whether
    it ran in the task that opened it (AnyIO requires that)."""
    import contextlib
    import mcp
    import mcp.client.streamable_http as streamable_http
    import src.mcp_oauth as mcp_oauth

    closes = []

    @contextlib.asynccontextmanager
    async def fake_client(url, http_client=None):
        opener = asyncio.current_task()
        try:
            # mcp>=2: (read_stream, write_stream), no session-id getter.
            yield (object(), object())
        finally:
            closes.append(asyncio.current_task() is opener)

    class FakeSession:
        def __init__(self, *a):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

    FakeSession.initialize = initialize
    monkeypatch.setattr(streamable_http, "streamable_http_client", fake_client)
    monkeypatch.setattr(mcp, "ClientSession", FakeSession)
    monkeypatch.setattr(mcp_oauth, "build_provider", lambda *a, **k: None)
    return closes


def test_failed_http_connect_closes_transport_in_its_own_task(monkeypatch):
    """#5518: a failed connect left its transport for the GC, which exited the
    AnyIO cancel scope from the wrong task and kept the event loop spinning."""
    async def initialize(self):
        raise RuntimeError("Session terminated")

    closes = _patch_http_transport(monkeypatch, initialize)
    mgr = McpManager()

    ok = asyncio.run(mgr._start_http_connect("s1", "remote", "http://x/mcp/", wait=2))

    assert ok is False
    assert mgr._connections["s1"]["status"] == "error"
    assert "Session terminated" in mgr._connections["s1"]["error"]
    assert closes == [True]
    assert "s1" not in mgr._stacks


def test_cancelled_http_connect_closes_transport(monkeypatch):
    """Deleting a server mid-connect cancels the connect task; the transport
    must still be closed rather than leaked."""
    async def initialize(self):
        await asyncio.sleep(3600)

    closes = _patch_http_transport(monkeypatch, initialize)
    mgr = McpManager()

    async def run():
        await mgr._start_http_connect("s1", "remote", "http://x/mcp/", wait=0.05)
        await mgr.disconnect_server("s1")
        await asyncio.sleep(0)

    asyncio.run(run())
    assert closes == [True]
