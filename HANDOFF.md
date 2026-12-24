# Handoff: odysseus

For any model or person picking this repo up without the earlier chats. Written 2026-12-24. Code and docs in this repo win over this page when they differ.

Wizard's fork of Odysseus.

## Read first
- **Read the longer notes too:** this repo's branch `handoff` has its own `HANDOFF.md` with branches, build steps and ordered tasks. The plan below is newer.
- `README.md`, `ROADMAP.md`.
- Handoff share: `threads/odysseus-mcp-cleanup.md`.

## Where things stand
- Default branch is `dev`, the safe one to deploy.
- PR 2 merges upstream with a new agent loop. It is held back on purpose. Its fixes (`df16a32`) passed on a test copy on 2026-12-21, except one: a server that reconnects after it already answered in the same turn fails on its next call. Branch `handoff` holds PR 2, so don't deploy that branch.
- The fork uses MCP SDK v2 (`mcp>=2`) and upstream pins `mcp<2`. That is about 430 changed lines in `mcp_manager.py`, four rewritten built-in MCP servers, and most of the conflicts at each sync.

## Next steps
- Not started, left to local models: on a new branch off PR 2, go back to upstream's v1 MCP layer.
- Keep only small patches on top: HTTP headers (several MCP servers log in with them), the per-chat toggle, trusted servers, the call timeout, the stream-crash guard and the `manage_mcp` hint.
- Then run the same MCP tests against production, plain upstream (`dd598be`), PR 2 (`df16a32`) and the new branch, and pick the best one with Wizard.

## Build and check
- See `README.md`. Test on a copy with a copy of the data, never on production.

## Don't
- Don't squash upstream merges.
- Don't put addresses, hostnames, logins, people's names or keys in this repo. Secrets live in environment files on the servers; docs name the variable only.
- Don't deploy, restart or change live settings without Wizard's OK. Tag the running image first so there is a way back.

## The rest of the notes
The full handoff (all systems, live paths, per-topic notes, project memory) is on the homelab NAS share: `HomeLab/handoff/START-HERE.md`. It isn't in this repo because it holds private details.
