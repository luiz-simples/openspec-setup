# intent-driven-repo

Fork of `intent-driven` (github.com/intent-driven-dev/openspec-schemas) hardened
for a multi-repository system where one OpenSpec Store is the source of truth and
many code repos consume it.

Same artifact chain: `proposal -> specs -> design -> adr -> tasks`.

## What is added on top of `intent-driven`

| Artifact | Guarantee enforced |
|---|---|
| `proposal.md` | `## Scope` yaml block: exactly one `target_repo`, `domain` from the ontology, `contract_refs` into the Store, `blast_radius: single-repo`. Cross-repo work must be split into separate changes. |
| `spec.md` | Deterministic GIVEN/WHEN/THEN per requirement: happy path, idempotency, contract limits, partial failure / SAGA compensation (or explicit `N/A`). |
| `design.md` | Contracts before code (OpenAPI 3.1 / AsyncAPI, topics, DLQ, idempotency key) plus mandatory Idempotency, SAGA, Data & Migrations (N-1 compatible), Observability and Adversarial & Failure Modes sections. |
| `adr.md` | Written only for genuinely structural decisions; lean references, no duplicated prose. |
| `tasks.md` | Five fixed test-first groups: contract+infra (MiniStack :4566), domain unit, implementation + real integration, acceptance 1:1 with scenarios + lint/typecheck, adversarial closure. Every task carries an `[agent-name]` routing tag and a `-> verify:` clause. |
| `apply` | Main session is a thin dispatcher: delegate per tag, accept <=20-line reports, check `[x]` only on evidence. |

## Governance scripts (in the Store, `openspec/scripts/`)

- `validate_governance.py` — pre-apply / pre-archive gate: scope fields,
  forbidden synonyms, unknown domain or `target_repo`, breaking contract changes
  without a version bump.
- `rebuild_spec_index.py` — regenerates `SPEC_INDEX.md`,
  `CONTRACTS_REGISTRY.md`, `ADR_INDEX.md`.

## Install location

Resolved by OpenSpec in this order: `<repo>/openspec/schemas/<name>`,
`~/.local/share/openspec/schemas/<name>`, package built-in. This variant is
installed in the global directory by the bootstrap, and copied into each new
Store by `ospec-init-system`.
