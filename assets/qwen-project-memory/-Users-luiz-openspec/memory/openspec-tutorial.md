---
name: openspec-tutorial
description: Two playbooks at ~/openspec — TUTORIAL.md (full reference) and TUTORIAL-SIMPLES.md (user's preferred single-path, didactic version); check them before re-explaining.
metadata:
  type: reference
---

Created 2026-12-31 at the project root (`~/openspec/TUTORIAL.md`) at the user's request.
It documents, in PT-BR and verified against the real CLI surface (OpenSpec 2.5.0):

- §1–2 new project (`ospec-init-system`) and repo linking (`ospec-link-repo`, workset,
  `openspec context --json` check), with the warning to edit `ONTOLOGY.yaml` before the
  first change (strict domain gate).
- §3–5 the full change lifecycle: `openspec new change <n> --schema intent-driven-repo`,
  the 5 artifacts and required `## Scope` block, contracts-first validation
  (`npx -y @apidevtools/swagger-cli`, `asyncapi`), gates (`--strict` +
  `validate_governance.py --root <store> --include-main`), thin-dispatcher apply,
  archive → `rebuild_spec_index.py` → git commit.
- §7 brownfield/legacy path: `ospec-link-repo --legacy` → `LEGACY-BASELINE.md`
  (inventory → legacy-archaeologist → characterization baseline changes → ACL → gates).
- §8 anti-patterns with token costs.

**TUTORIAL-SIMPLES.md** (created 2026-12-31, later session): the user found the original
confusing — "muitas opções de customização" — and asked for a clear, didactic,
step-by-step version for a simple flow. It walks through two example projects
(`loja` with loja-api + loja-web, `rh` with rh-api): init → minimal ontology edit →
`ospec-link-repo` → `openspec context` check, then a compact propose/apply/archive
section, command table and 5 rules. Every command was verified by actually running a
throwaway demo in `/tmp` (two stores, three linked repos, change routed to store),
fully cleaned up afterwards.

**How to apply:** for "how do I do X" questions, point to TUTORIAL-SIMPLES.md first
(the user's declared default: single happy path, no variants); TUTORIAL.md remains the
reference for advanced options (`--remote`, `--legacy`, custom agents). Keep both in
sync when the workflow changes. Note: `ospec-init-system` has **no `--help`** — read
the script header for usage (see [[openspec-global-assets]]).
See [[multi-repo-specs-system]].
