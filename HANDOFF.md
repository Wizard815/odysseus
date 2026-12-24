# HANDOFF: odysseus

State on 2026-12-24.

## What this is

Fork of odysseus-dev/odysseus: a self-hosted AI workspace (chat, agents, MCP tools, documents). It uses Argos as its model host. Default branch: `dev`. License AGPL-3.0, which cannot be changed.

## State

- `dev` = `730382e6c`, still on the **old** agent loop. This is the safe branch to deploy.
- **PR 2 is open and deliberately not merged.** Branch `claude/project-thread-lqalil`, head `df16a320c`. It merges 99 upstream commits, including Harness V2, which replaces the agent loop.
- `handoff` (this branch) = PR 2's head + this file.

Why it waits: the first real test (2026-12-21) found the per-chat Connectors toggle not enforced, third-party MCP tools hidden from the model, and tools dead for the rest of a turn after an MCP reconnect. `df16a320c` fixes all three, but nobody has run it on a live instance yet.

## Next tasks, in order

1. **Retest PR 2** on a separate instance with a copy of the data, never on production:
   - Set `ODYSSEUS_TRUSTED_MCP_SERVERS=*` (or a comma list of server ids). Without it, third-party MCP tools stay hidden.
   - Switch a connector off in chat A. Its tools must be gone there and still work in chat B.
   - Call a tool on an HTTP MCP server.
   - Restart an MCP server in the middle of a turn. Later calls in that turn must work.
   - Delete, remove and similar tools must ask for approval on every call.
2. If all pass, merge PR 2 into `dev` with a merge commit, not a squash.
3. Expect many more "Allow this exact operation?" prompts, even for read-only tools. Ask the owner whether that is acceptable.
4. Upstream's new `/api/argos` connection panel reports `configured: false`. Not set up yet.

## Where the fixes live

- Per-chat deny: `routes/chat_routes.py` (`stream_with_save`, `_turn_request_authority`) and `canonical_catalog.registered_schemas`.
- Trusted servers: `src/tool_capabilities.py`, `src/agent_runtime/authority.py`.
- Reconnect: `src/agent_runtime/remote_resources.py`, `_resealed_mcp_reconnect`.

## Traps

- `@with_request_authority` must sit directly above `stream_agent_loop` in `src/agent_loop.py`. The wrapper restricts authority before the body runs, so a deny inside the loop does nothing.
- Dropped with the old loop: whole-server MCP expansion, the live schema re-pull, stuck detector, crash safety net and fake-success guard. Tests showed upstream handles the last three fine.
- Tests: 210 to 260 tests (browser and TLS) fail on plain upstream in a bare container. Compare against an upstream worktree, do not aim for 0.
- `codex-gallery-tasks-tools` and `archive/fork-dev-2026-10-12` are old lines of about 88 commits each. Do not merge them. Pick single commits if a feature is missing.

## Rules

- Merge upstream with a merge commit. No IP addresses, server paths or tokens in this public repo.
