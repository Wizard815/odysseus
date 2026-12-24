# Handoff: odysseus

For any model or person picking this repo up without the earlier chats. Written 2026-12-24. Code and docs in this repo win over this page when they differ.

Wizard's fork of Odysseus.

## Read first
- **Read the longer notes too:** this repo's branch `handoff` has its own `HANDOFF.md` with branches, build steps and ordered tasks.
- `README.md`, `ROADMAP.md`.

## Where things stand
- Default branch is `dev`, the safe one to deploy. PR 2 merges upstream with a new agent loop. It is held back on purpose: its first real test found three faults, and the fixes haven't been run live. Branch `handoff` holds PR 2, so don't deploy that branch.

## Next steps
- Retest PR 2 on a copy, following the list on branch `handoff`, then merge with a merge commit.

## Build and check
- See `README.md`.

## Don't
- Don't squash upstream merges.
- Don't put addresses, hostnames, logins, people's names or keys in this repo. Secrets live in environment files on the servers; docs name the variable only.
- Don't deploy, restart or change live settings without Wizard's OK. Tag the running image first so there is a way back.

## The rest of the notes
The full handoff (all systems, live paths, per-topic notes, project memory) is on the homelab NAS share: `HomeLab/handoff/START-HERE.md`. It isn't in this repo because it holds private details.
