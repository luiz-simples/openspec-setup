---
name: setup-migration
description: Initiative (2026-12-31) to port the full Qwen+OpenSpec+agents setup from Mac Studio M4 to MacBook M1; bootstrap repo + install.sh proposed, awaiting go-ahead.
metadata:
  type: project
---

User wants to take the entire installed setup (Qwen CLI + OpenSpec + agents +
customizations) to their second machine (MacBook M1; current machine is Mac Studio M4).
They suggested a shell setup script; on 2026-12-31 I recommended a **bootstrap git repo**
(e.g. `~/openspec-setup`) with versioned assets + an idempotent `install.sh` instead of a
monolithic script or plain rsync. **User has not yet approved — awaiting go-ahead.**

Proposed scope:
- Assets in repo: `~/.openspec-templates/` (blueprint + ministack.env), `~/.local/bin/ospec-*`,
  `~/.local/share/openspec/schemas/`, `~/.qwen/` agents/skills/settings/commands, tutorials.
- `install.sh`: brew/node → npm i -g qwen + openspec → copy/symlink assets → smoke tests.
- **Credentials stay OUT of the repo** (oauth/API keys in `~/.qwen`, `.env`); re-auth once
  on the new machine.
- Stores (`*-specs`) are NOT part of bootstrap: clone each repo and `openspec store register`.
- Both machines arm64 macOS → no architecture issues, reinstall + copy is enough.

**Why:** user values reproducible, versioned customizations (agents/schema/blueprint have
changed repeatedly) over a one-off copy.

**How to apply:** if the user says yes, build the repo + script per this scope; keep secrets
excluded and verify by running the smoke tests. See [[multi-repo-specs-system]] and
[[openspec-global-assets]].
