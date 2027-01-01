---
name: multi-repo-specs-system
description: OpenSpec stores base dir; stale registrations await cleanup consent; seeded ontology fails gate; user adopted manual ontology flow (explore → domain-architect → gate → propose); openspec-ontology skill still awaiting go-ahead.
metadata:
  type: project
---

`/Users/luiz/openspec` is the base directory where this user keeps OpenSpec **Stores**
(source-of-truth repos) for a multi-repository system, with code repos living elsewhere
and pointing at them via `openspec/config.yaml store: <id>`.

Facts established on 2026-12-31:

- Registered stores: `udv-plataformas` and `tesourarias`. Existing worksets reference
  members `faixa-api`, `faixa-pwa`, `mural-api`, `mural-pwa`, `mobile`, `whatsender`
  (udv-plataformas) and `api` (tesourarias) — that is the shape of their system:
  APIs, PWAs, a mobile app and workers per product line.
- **Those store folders are still absent** (re-confirmed 2026-12-31, later session):
  `openspec store list` shows only `udv-plataformas` and `tesourarias`, both pointing at
  non-existent dirs; the root now holds just `TUTORIAL.md`, `TUTORIAL-SIMPLES.md` and
  `.qwen/` (the earlier leftover `udv-plataformas/ministack/` is gone). The `platform`
  workset still references the missing udv-plataformas repos. The stale global
  `defaultStore: udv-plataformas` was unset earlier; registrations/worksets were left
  intact. Cleanup via `openspec store unregister tesourarias udv-plataformas` was
  offered to the user on 2026-12-31 — **no answer yet**, don't remove without consent.
  → Always confirm with `openspec store list --json` / `openspec context` instead of
  assuming a store path exists.
- The blueprint `ONTOLOGY.yaml` still ships **seeded example bounded contexts** (`orders`,
  `payments`, with repos `api-orders` / `api-payments`). `validate_governance.py`
  intentionally BLOCKS an unknown `domain`/`target_repo`, so until the user replaces the
  seed with real bounded contexts no change will pass the gate.
  → If a governance run fails on DOMAIN_UNKNOWN, that is the unfilled template, not a
  wrong change.

Ontology workflow (decided 2026-12-31): user asked whether a dedicated agent should
create/structure the ontology (like `openspec-explore`). Recommended a **skill
`openspec-ontology`** instead of a new agent (an isolated agent would invent domain
vocabulary unvalidated — the gate exists to protect it). User then **confirmed the
manual flow** and it was validated back to them:
1. `openspec-explore` — think through capabilities, repos, ownership in the main session;
2. invoke the existing `domain-architect` agent with the exploration summary → returns
   `bounded_contexts` (owner_repo/owns/not_owns) + `canonical_terms`;
3. write `ONTOLOGY.yaml` in the store and prove it with `validate_governance.py`;
4. only then `openspec-propose` (the change's `domain` now exists, gate won't block).
The skill would just package this same flow — **creation still awaits explicit go-ahead**;
use the manual flow in the meantime.

**Why:** the whole setup exists to eliminate rework and cross-repo blast radius: one
OpenSpec change = one repository = one bounded context, contracts-first, tests before
implementation, adversarial review single-pass.

**How to apply:** when working here, resolve the OpenSpec root first, read
`SPEC_INDEX.md` / `CONTRACTS_REGISTRY.md` / `ADR_INDEX.md` before opening specs, never
read `openspec/changes/archive/**` unless asked for history, and keep all local AWS
traffic on MiniStack. See [[openspec-global-assets]] and [[user-profile]].
