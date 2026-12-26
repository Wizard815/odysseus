# HANDOFF: odysseus

State on 2026-12-26.

## What this is

Fork of odysseus-dev/odysseus: a self-hosted AI workspace (chat, agents, MCP tools, documents). It uses Argos as its model host. Default branch: `dev`. License AGPL-3.0, which cannot be changed.

## State

- PR 2 was merged into `dev` on 2026-12-24 (`4168bd66`). It brings 99 upstream commits, including Harness V2, which replaces the agent loop.
- **Do not deploy `dev` yet.** The last commit with the old, proven agent loop is `730382e6c`. Deploy or go back to that until the retest below passes.
- `handoff` has the same code as `dev`.
- Why: the first real test (2026-12-21) found the per-chat Connectors toggle not enforced, third-party MCP tools hidden from the model, and tools dead for the rest of a turn after an MCP reconnect. `df16a320c` fixes them and passed on a test copy, with one fault left: a server that reconnected after it had already answered in the same turn failed on its next call. That fault is fixed on 2026-12-26 and tested against real stdio and HTTP servers that are killed mid-turn (`tests/test_mcp_midturn_reconnect.py`). None of this has run in production.
- The fork uses MCP SDK v2 (`mcp>=2`) and upstream pins `mcp<2`. That is about 430 changed lines in `mcp_manager.py`, four rewritten built-in MCP servers, and most of the conflicts at each sync.

## Next tasks, in order

1. **Retest `dev`** on a separate instance with a copy of the data, never on production:
   - Set `ODYSSEUS_TRUSTED_MCP_SERVERS=*` (or a comma list of server ids). Without it, third-party MCP tools stay hidden.
   - Switch a connector off in chat A. Its tools must be gone there and still work in chat B.
   - Call a tool on an HTTP MCP server.
   - Restart an MCP server in the middle of a turn, after it has answered once. Later calls in that turn must work.
   - Delete, remove and similar tools must ask for approval on every call.
2. **Try going back to upstream's v1 MCP layer** on a new branch off `dev` (not started). Keep only small patches on top: HTTP headers (several MCP servers log in with them), the per-chat toggle, trusted servers, the call timeout, the stream-crash guard and the `manage_mcp` hint. Run the same MCP tests against production, plain upstream (`dd598be`), `df16a32` and the new branch, and pick the best with the owner.
3. Deploy only the version that wins. Reverting the merge is possible (`git revert -m 1 4168bd66`) but makes the next upstream sync harder.
4. Expect many more "Allow this exact operation?" prompts, even for read-only tools. HTTP and SSE servers ask on every call after their first answer in a turn, also when they are trusted, because `_is_authorized_local_mcp_continuation` only covers stdio servers. Ask the owner whether that is acceptable.
5. Upstream's new `/api/argos` connection panel reports `configured: false`. Not set up yet.

## Where the fixes live

- Per-chat deny: `routes/chat_routes.py` (`stream_with_save`, `_turn_request_authority`) and `canonical_catalog.registered_schemas`.
- Trusted servers: `src/tool_capabilities.py`, `src/agent_runtime/authority.py`.
- Reconnect: `src/agent_runtime/remote_resources.py`, `backend_is_sealed` and `sealed_mcp_offline`. Use `backend_is_sealed` wherever a live MCP identity is compared with the request's seal; a plain `in authority.backend_resources` breaks after a reconnect.
- Connection ownership: `src/mcp_manager.py`, `_own_connection`. Every transport is opened and closed by its own task. Closing one from a chat turn cancels that turn.

## Traps

- `@with_request_authority` must sit directly above `stream_agent_loop` in `src/agent_loop.py`. The wrapper restricts authority before the body runs, so a deny inside the loop does nothing.
- Dropped with the old loop: whole-server MCP expansion, the live schema re-pull, stuck detector, crash safety net and fake-success guard. Tests showed upstream handles the last three fine.
- Tests: 210 to 260 tests (browser and TLS) fail on plain upstream in a bare container. Compare against an upstream worktree, do not aim for 0.
- `codex-gallery-tasks-tools` and `archive/fork-dev-2026-10-12` are old lines of about 88 commits each. Do not merge them. Pick single commits if a feature is missing.

## Rules

- Merge upstream with a merge commit. No IP addresses, server paths or tokens in this public repo.

## The live setup

- Do not deploy, restart or change live settings without the owner's OK. Tag the running image first, so there is a way back.
- The full notes with live paths are on the homelab NAS share, in `HomeLab/rocm` (start at `README.md`) and `HomeLab/handoff` (start at `START-HERE.md`, then `threads/odysseus-mcp-cleanup.md`). They are not here because they hold private details.
