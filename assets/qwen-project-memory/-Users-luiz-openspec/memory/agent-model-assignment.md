---
name: agent-model-assignment
description: Per-agent model mapping for the 11 global agents — approved and APPLIED 2026-12-31; deepseek removed from the provider list.
metadata:
  type: project
---

Applied 2026-12-31 into `~/.qwen/agents/*.md` after user approval. Frontmatter uses the
**bare modelId** (`model: glm-5.4`), the documented subagent selector — NOT the
provider-qualified slash form. Effective mapping:

- `qwen4-max` (effort high): `domain-architect`, `adversarial-challenger`,
  `data-migration-specialist` — planning, single-pass red-team, irreversible migrations.
- `glm-5.4`: `contract-guardian` (high), `security-reviewer` (high), `golang-specialist`
  (medium), `laravel-specialist` (medium) — schema rigor and backend coding.
- `qwen3.8-flash`: `spec-compliance-auditor` (low), `ministack-qa-runner` (medium),
  `legacy-archaeologist` (high), `vue2-specialist` (medium) — volume/1M-context work.

Also applied the same day:

- `deepseek-v4.1-flash-1214` was **removed** from
  `settings.json → providers.qwencloud-token-plan.models` (128K window unfit for the volume
  agents; user approved). Backup of the edit: `~/.qwen/settings.json.bak-20261231-models`.
- `ospec-agent` writes a **bare** `model:` by category (backend/worker → glm-5.4,
  frontend/mobile → qwen3.8-flash) with a `--model <id>` override (strips any
  `qwencloud-token-plan/` prefix); `ospec-agent list` shows a MODEL column.

**Why:** user spends flagship tokens only on low-frequency, high-judgment agents; hard risk
is already filtered by the deterministic governance scripts.

**Critical gotcha (cost ~80 tool calls to diagnose 2026-12-31):** the interactive session
loads agent definitions into its registry ONCE at startup; `refreshAgents` re-registers the
cached `discoveredList` (triggered by model-info changes, NOT file edits) and does not re-read
`.md` files. So adding/editing `model:` mid-session does NOT take effect — subagents keep
inheriting the session model (`resolvedModel` = parent). Symptom: every subagent task record
shows the parent model regardless of frontmatter. **Fix requires restarting Qwen Code** (new
session reloads the registry). The subagent model selector accepts `inherit` / `fast` / bare
modelId / `authType:modelId` (colon); the `provider/modelId` slash form is the internal key
format, not the documented frontmatter selector.

**How to verify (after restart):** dispatch a tagged subagent and read
`~/.qwen/projects/<proj>/<session>/subagents/task-*.json` → `resolvedModel` must equal the
agent's assigned model, not the session model. `qwen agents list` (fresh process) always
shows the on-disk models, so it is NOT proof the running session loaded them.
