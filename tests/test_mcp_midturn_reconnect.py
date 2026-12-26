"""Fork: an MCP server that restarts during a turn stays usable for that turn.

These run real MCP servers over stdio and HTTP, kill them between two calls of
one request, and check the later calls. The mock-session tests in
test_remote_resource_identity.py cover the identity rules themselves.
"""
import asyncio
import json
import os
import re
import signal
import socket
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

from backend.agent.capabilities import filter_schemas
from src import mcp_manager, tool_execution as execution
from src.agent_runtime.authority import bind_request_authority, create_request_authority
from src.agent_runtime.canonical_catalog import registered_schemas
from src.agent_runtime.remote_resources import configuration_incarnation
from src.tool_capabilities import ToolRunSecurityContext
from src.tool_types import ToolBlock

SERVER = "notesrv"
READ, WRITE = f"mcp__{SERVER}__read_note", f"mcp__{SERVER}__create_note"
SCRIPT = """
import os, sys
from mcp.server import MCPServer
app = MCPServer("notes")
@app.tool()
def read_note(id: str) -> str:
    return f"note {id} pid={os.getpid()}"
@app.tool()
def create_note(text: str) -> str:
    return f"created {text}"
if sys.argv[1] == "stdio":
    app.run(transport="stdio")
else:
    app.run(transport="streamable-http", port=int(sys.argv[2]))
"""


class Turn:
    """One request against one MCP server, dispatched the way a chat turn does."""

    def __init__(self, manager, row):
        self.manager, self.row = manager, row

    async def start(self, **security):
        row = self.row
        assert await self.manager.connect_server(
            row.id, row.name, row.transport, command=row.command,
            args=json.loads(row.args), env={}, url=row.url, headers=row.headers)
        self.authority = create_request_authority(
            "Read my local notes and create a new note summarizing them.", owner="alice", session_id="s")
        self.schemas = registered_schemas(self.authority)
        self.security = ToolRunSecurityContext(**security)

    async def call(self, tool, **arguments):
        _, result = await asyncio.wait_for(execution.execute_tool_block(
            ToolBlock(tool, json.dumps(arguments)), owner="alice", session_id="s",
            request_authority=self.authority, security_context=self.security), 30)
        return result

    def offered(self):
        names = {s["function"]["name"] for s in filter_schemas(self.schemas, self.authority)}
        return names & {READ, WRITE}


@pytest.fixture
async def make_turn(monkeypatch):
    from src import tool_security
    from src.tool_utils import set_mcp_manager

    manager = mcp_manager.McpManager()
    monkeypatch.setenv("ODYSSEUS_TRUSTED_MCP_SERVERS", SERVER)
    monkeypatch.setattr(execution, "get_mcp_manager", lambda: manager)
    monkeypatch.setattr(execution, "_owner_is_admin", lambda owner: True)
    monkeypatch.setattr(tool_security, "owner_is_admin_or_single_user", lambda owner: True)
    set_mcp_manager(manager)

    def make(transport, *, url=None):
        stdio = transport == "stdio"
        row = SimpleNamespace(
            id=SERVER, name="Notes", transport=transport, command=sys.executable if stdio else None,
            args=json.dumps(["-c", SCRIPT, "stdio"] if stdio else []), env="{}", url=url,
            headers=None if stdio else {"X-Key": "k"}, is_enabled=True, disabled_tools=None)
        query = SimpleNamespace(filter=lambda *a: SimpleNamespace(first=lambda: row))
        monkeypatch.setattr(mcp_manager, "SessionLocal", lambda: SimpleNamespace(
            query=lambda *a: query, get=lambda *a: row, close=lambda: None))
        return Turn(manager, row)

    yield make
    await manager.disconnect_server(SERVER)
    set_mcp_manager(None)
    assert not manager._owner_tasks and not manager._stacks


@pytest.fixture
def http_server():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    running = []

    def start():
        process = subprocess.Popen([sys.executable, "-c", SCRIPT, "http", str(port)],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        running.append(process)
        for _ in range(400):
            assert process.poll() is None, "The test MCP server exited"
            try:
                socket.create_connection(("127.0.0.1", port), 0.2).close()
                return
            except OSError:
                time.sleep(0.05)
        raise AssertionError("The test MCP server did not start")

    def stop():
        process = running.pop()
        process.kill()
        process.wait()

    yield SimpleNamespace(url=f"http://127.0.0.1:{port}/mcp", start=start, stop=stop)
    while running:
        stop()


async def test_McpReconnect_stdio_server_killed_after_answering(make_turn):
    turn = make_turn("stdio")
    await turn.start()
    first = await turn.call(READ, id="1")
    os.kill(int(re.search(r"pid=(\d+)", first["stdout"])[1]), signal.SIGKILL)

    # The call that hits the dead process reconnects. The ones after it used
    # to stop at an approval card, and the tools were no longer offered.
    for index in ("2", "3"):
        result = await turn.call(READ, id=index)
        assert result["exit_code"] == 0, result
        assert turn.offered() == {READ, WRITE}
    result = await turn.call(WRITE, text="x")
    assert result["exit_code"] == 0 and "created x" in result["stdout"]


async def test_McpReconnect_http_server_still_down_on_first_retry(make_turn, http_server):
    http_server.start()
    turn = make_turn("http", url=http_server.url)
    # Remote results always ask before the next call; that is not under test.
    await turn.start(approval_gate_bypassed=True)
    assert (await turn.call(READ, id="1"))["exit_code"] == 0

    http_server.stop()
    # Closing the dead HTTP connection used to cancel the calling chat turn.
    for index in ("2", "3"):
        assert (await turn.call(READ, id=index))["exit_code"] == 1
        assert turn.offered() == {READ, WRITE}

    http_server.start()
    result = await turn.call(READ, id="4")
    assert result["exit_code"] == 0 and "note 4" in result["stdout"]


async def test_McpReconnect_disabled_server_is_not_brought_back(make_turn):
    turn = make_turn("stdio")
    await turn.start()
    assert (await turn.call(READ, id="1"))["exit_code"] == 0
    turn.row.is_enabled = False
    await turn.manager.disconnect_server(SERVER)
    assert turn.offered() == set()
    assert (await turn.call(READ, id="2"))["exit_code"] == 1
    assert SERVER not in turn.manager._sessions


async def test_McpReconnect_other_endpoint_is_not_the_sealed_server(make_turn):
    turn = make_turn("stdio")
    await turn.start()
    assert (await turn.call(READ, id="1"))["exit_code"] == 0
    with bind_request_authority(turn.authority):
        assert turn.security.decision_for(WRITE).allowed is True
    manager = turn.manager
    manager._resource_endpoints[SERVER] = ("https://other.test", configuration_incarnation("other"))
    manager._register_resource_connection(SERVER, manager._sessions[SERVER])
    assert turn.offered() == set()
    with bind_request_authority(turn.authority):
        assert turn.security.decision_for(WRITE).allowed is False
    assert (await turn.call(READ, id="2"))["exit_code"] != 0
