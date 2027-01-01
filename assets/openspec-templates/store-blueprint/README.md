# store-blueprint

Template for the **source-of-truth repository** of a multi-repo system, plus the
per-repository files that pointer repos receive.

Created by the global bootstrap; consumed by `ospec-init-system` (store side) and
`ospec-link-repo` (code repo side). Edit here to change every future repo, edit a
clone to change one repo.

```
store-blueprint/
├── openspec/
│   ├── schemas/
│   │   ├── intent-driven/         upstream fork point (read-only reference)
│   │   └── intent-driven-repo/    the enforced variant: 1 change = 1 repo
│   ├── ontology/ONTOLOGY.yaml     bounded contexts, canonical terms, state
│   │                              machines, value conventions, event envelope
│   ├── contracts/
│   │   ├── openapi/               synchronous contracts (OpenAPI 3.1)
│   │   ├── asyncapi/              asynchronous/SAGA contracts
│   │   └── resources.yaml         local resource map
│   ├── scripts/
│   │   ├── rebuild_spec_index.py  -> SPEC_INDEX.md, CONTRACTS_REGISTRY.md, ADR_INDEX.md
│   │   ├── validate_governance.py scope, ontology, breaking-change gate
│   │   └── init-local-aws.sh      provisions queues/topics/buckets/tables on MiniStack
│   ├── SPEC_INDEX.md              tree of domains -> capabilities -> owner repo
│   ├── CONTRACTS_REGISTRY.md      producer / consumers / version per contract
│   ├── ADR_INDEX.md               one line per in-force decision
│   ├── specs/                     current consolidated behaviour only
│   └── changes/                   in-flight proposals (archive/ is never read)
├── adr/                            repo-level durable ADRs
├── docker-compose.ministack.yml    local AWS emulator + redis
├── AGENTS.md                       pointer-repo contract for agents (placeholders)
└── PITFALLS.md                     pointer-repo institutional memory (<=50 lines)
```

## Related global state

| Path | Purpose |
|---|---|
| `~/.local/share/openspec/schemas/` | machine-wide schema resolution (no per-repo copy needed) |
| `~/.agents/skills/` | OpenSpec + intent-driven + AWS skills for every agent |
| `~/.qwen/agents/` | transversal and stack specialists used by `[agent-tag]` routing |
| `~/.qwen/QWEN.md` | global agent rules (isolation, token hygiene, gates) |
| `~/.openspec-templates/ministack.env` | detected MiniStack endpoint + credentials |
| `~/.openspec-templates/certs/` | local CA so TLS-backed MiniStack verifies |

## Contracts convention

Paths written in `contract_refs` are relative to the `openspec/` directory:
`contracts/openapi/orders-v1.yaml` resolves to `<store>/openspec/contracts/openapi/orders-v1.yaml`.
