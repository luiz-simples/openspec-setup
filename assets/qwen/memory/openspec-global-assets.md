---
name: openspec-global-assets
description: Machine-level OpenSpec/Qwen assets this user relies on - blueprint, global schema dir, ministack.env, ospec-* CLIs, agents and skills.
metadata:
  type: reference
---

Built on 2026-12-31; lives outside any repository, so it applies to all their projects.

- `~/.openspec-templates/store-blueprint/` — template for a spec "Store" repo: schema
  copies (`intent-driven` upstream fork + customized `intent-driven-repo`),
  `openspec/ontology/ONTOLOGY.yaml`, governance scripts, `docker-compose.ministack.yml`,
  and the `AGENTS.md` / `PITFALLS.md` templates (placeholders `__REPO__`, `__STORE__`,
  `__MINISTACK_MODE__`) that pointer repos receive.
- `~/.openspec-templates/ministack.env` + `certs/ministack-rootCA.pem` — **always source
  this before local AWS work.** This machine's MiniStack runs with `USE_SSL=1, AUTH=true`,
  so it answers on `https://localhost:4566` only; plain `http://` times out.
- `~/.local/share/openspec/schemas/` — OpenSpec's *user override* schema directory.
  Resolution order is `<repo>/openspec/schemas/<name>` → here → package built-in, so
  installing a schema here makes it resolvable in every repo without copying files.
- `~/.local/bin/ospec-init-system`, `ospec-link-repo`, `ospec-agent`, `context7-mcp` —
  store bootstrap, pointer-repo linking (+ workset creation), stack-specialist factory,
  and the Context7 launcher that injects `CONTEXT7_API_KEY` from `~/.qwen/mcp.env`
  (Qwen's MCP `env` block has no documented `${VAR}` expansion — only hooks interpolate).
- `~/.agents/skills/` — global skills location both OpenSpec (`init --scope global
  --tools agents`) and Qwen Code use; 21 skills installed.
- `~/.qwen/agents/` — transversal subagents + generated stack specialists.
- `~/.qwen/QWEN.md` — global agent rules (directory isolation, index-first reading,
  MiniStack/aws-mcp/context7 usage, single-pass adversarial budget).

Durable gotchas that cost real debugging time:

- A pointer repo's `openspec/config.yaml` `store:` field is only consulted when the local
  `openspec/` dir holds **config only** — creating `specs/` or `changes/` there silently
  wins over the store.
- Agent frontmatter: `description: ...: ...` (unquoted colon) makes the agent fail to
  load with only a generic "errors loading agent configs". Same trap for list items in
  `openspec/config.yaml` `rules:`.
- MiniStack quirks are recorded in the blueprint `PITFALLS.md` template (SNS subscribe
  wants the queue ARN not URL; `maxReceiveCount` not `maximumReceiveCount`; `ListQueues`
  is eventually consistent).
- The store scripts (`init-local-aws.sh`, `validate_governance.py`,
  `rebuild_spec_index.py`) live at the **store** root — a pointer repo's `openspec/`
  holds config only, so `./openspec/scripts/...` from the repo always fails. Run them
  with the store path (`--root "$PLANNING_HOME"`; `init-local-aws.sh` looks for
  `openspec/contracts` under its root). Blueprint `AGENTS.md` was fixed to say this on
  2026-12-31; repos linked before that carry the broken instruction.
- Contract validators: `asyncapi` is on PATH via nodenv shims; `swagger-cli` is **not**
  installed globally — use `npx -y @apidevtools/swagger-cli`.
- `ospec-init-system` has **no `--help`**: it treats `--help` as the project name and
  `mkdir -p`s `<base>/--help-specs` before failing — leaves a junk dir to clean up.
  Usage lives in the script's header comment (`sed -n '2,7p'`); same for `ospec-link-repo`.
- `openspec store remove <id>` and `openspec workset remove <name>` refuse
  non-interactively without `--yes`; `store unregister` forgets the registration without
  touching files, `store remove --yes` also deletes the folder. Verified 2026-12-31 by
  creating and fully dismantling a two-store demo (init → link → new change → cleanup).
- Agent models: provider id `qwencloud-token-plan`. Subagent frontmatter uses the **bare
  modelId** (`model: glm-5.4`) — the documented selector (`inherit`/`fast`/bare id/`authType:id`);
  the `provider/id` slash form is only the internal key, not the frontmatter selector. Models:
  `qwen4-max` (1M, vision, effort low/high/xhigh — flagship), `glm-5.4` (1M, thinking, coder),
  `qwen3.8-flash` (1M, vision, effort low — volume), plus `auto`; `deepseek-v4.1-flash-1214`
  **removed** 2026-12-31 (128K, no thinking). Per-model prefs key:
  `model.preferences["qwencloud-token-plan/<id>"]` (`reasoning.effort`, `contextWindow`).
  **Gotcha:** the running session caches agent definitions at startup and does NOT re-read
  `.md` edits mid-session — after changing `model:` you must **restart Qwen Code** or subagents
  keep inheriting the session model. Verify via `subagents/task-*.json → resolvedModel`, not
  `qwen agents list` (fresh process always shows on-disk models).
- `/compact` on model `auto` fails in qwen 1.0.0-preview.2 because the `auto` provider entry
  had no `contextWindow` (CLI can't compute the compaction budget; upstream itself accepts
  `auto` fine). Fixed 2026-12-31 by setting `contextWindow: 1000000` on the auto entry and in
  `model.preferences["qwencloud-token-plan/auto"]`. Dead top-level settings keys that this
  build silently ignores (removed): `fastModel`, `compactionModel`, `context` — there is **no**
  persisted compaction-model setting; /compact always follows the active main model (per-session
  override via the /model dialog). Real compression settings live under top-level
  `compression.autoCompact.*` (only `maxConsecutiveFailures`; thresholds are computed or via
  `AUTOCOMPACT_PCT_OVERRIDE`/`AUTOCOMPACT_WINDOW` env).
