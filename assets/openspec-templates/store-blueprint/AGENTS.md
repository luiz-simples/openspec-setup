# AGENTS.md — __REPO__ (pointer repo of store __STORE__)

You work on exactly one repository: `__REPO__`. The source of truth for specs,
contracts, ontology and ADRs is the OpenSpec store `__STORE__`.

## 1. Hard directory isolation

- Work only inside `pwd` plus the store root reported by `openspec context --json`
  (`planningHome.root`). Nothing else.
- Never `ls`, `find`, `grep`, `rg`, glob or read outside those two trees. Never
  walk `../`. Never read a sibling repository, your home directory or system
  paths to "understand" something.
- If information seems to live in another repo, it belongs in a contract in the
  store. Say so, create a separate change there, and stop.
- Unknown path? Ask instead of probing the filesystem.

## 2. Token hygiene (indexed reading)

Read in this order, and stop as soon as the answer is found:
1. `openspec/SPEC_INDEX.md`, `openspec/CONTRACTS_REGISTRY.md`, `openspec/ADR_INDEX.md`
2. `openspec/ontology/ONTOLOGY.yaml` (mandatory before any propose)
3. only the specs/contracts/ADR rows that match `domain` of the change
4. `./PITFALLS.md` in this repo before touching code

Never read `openspec/specs/**` wholesale. Never read `openspec/changes/archive/**`
in a normal propose/apply session — active specs are the current state; history
stays archived. Big searches belong to a subagent that returns conclusions, not
file dumps.

## 3. Tools

- Library/framework/SDK APIs: query MCP `context7` for the version pinned in this
  repo's manifest. Never guess a signature from memory.
- AWS architecture, IAM, quotas, service limits: MCP `aws-mcp`.
- Local execution: MiniStack only. Never real AWS in automated tests.
  `source ~/.openspec-templates/ministack.env` first (this machine's endpoint is
  __MINISTACK_MODE__ on :4566), then:
  `AWS_ACCESS_KEY_ID=test AWS_SECRET_ACCESS_KEY=test AWS_DEFAULT_REGION=us-east-1`
  and `bash "$PLANNING_HOME/openspec/scripts/init-local-aws.sh" --root "$PLANNING_HOME"`,
  where `PLANNING_HOME` is the store root from `openspec context --json`
  (`planningHome.root`) — the scripts live in the store, not in this repo.

## 4. Workflow

- Schema is `intent-driven-repo`: `proposal -> specs -> design -> adr -> tasks`.
- One change = one repository = one bounded context. `proposal.md` must carry a
  `## Scope` block with `target_repo: __REPO__`, `domain`, `blast_radius: single-repo`,
  `contract_refs`. A change needing code in another repo is two changes.
- Contracts (OpenAPI 3.1 / AsyncAPI, topics, DLQ, idempotency keys) exist in the
  store before any task that writes code.
- Specs are deterministic `GIVEN/WHEN/THEN`, covering happy path, idempotency
  (duplicate delivery), contract limits and SAGA compensation.
- Every task is `- [ ] X.Y [agent-name] action -> verify: evidence`.
- The main session is a dispatcher: delegate each task to its tagged subagent,
  accept at most 20 lines back, and mark `[x]` only when the stated verification
  actually passed.
- Gates: `python3 openspec/scripts/validate_governance.py <change>` before apply and
  archive; `python3 openspec/scripts/rebuild_spec_index.py` after changing specs,
  contracts or ADRs; `openspec validate <change> --type change --strict`.
- Adversarial review is single-pass: once at propose/design (`spec-attack`) and once
  after implementation (`test-saboteur`). Only `[BLOCKER]`/`[HIGH]` are reportable, no
  debate loops, a clean pass prints `ADVERSARIAL_CHECK: CLEAN`.
- Close every change with `[spec-compliance-auditor]`: 1:1 scenario-to-test traceability,
  green evidence, fresh indexes, ontology compliance.
- Migration of any kind: contract change, data migration, code behaviour —
  everything stays backward compatible with N-1 (expand, then contract).

## 5. Anti-bureaucracy

Do not run interviews. If the requirement is clear, produce the artifacts in one
pass. If something genuinely blocks the design, ask at most 12 direct questions,
each with a recommended default, then continue. Decisions you can make yourself
are yours to make and record.

## 6. Language

Use canonical terms from `ONTOLOGY.yaml`. A `forbidden_synonyms` word in code,
schema, route or event name is a defect. Money is integer cents + ISO-4217,
timestamps are ISO-8601 UTC, ids are UUIDv7/ULID, pagination is cursor-based.

## 7. Memory

`./PITFALLS.md` holds this repo's hard-won quirks, capped at 50 lines. Read it
before implementing; append one line when you learn something a future session
would waste an hour rediscovering. Do not paste specs, tutorials or style rules
into it.
