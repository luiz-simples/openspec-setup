<!-- Machine-checked by openspec/scripts/validate_governance.py. Keep key names exact. -->
## Scope

```yaml
target_repo: <one repository, e.g. api-orders>
domain: <bounded_context id from openspec/ontology/ONTOLOGY.yaml>
blast_radius: single-repo
contract_refs:
  - contracts/openapi/<file>.yaml
  - contracts/asyncapi/<file>.yaml
stack_agent: <stack>-specialist
```

## Why

<!-- 1-2 sentences (50-1000 chars). Problem, and why now. No implementation detail. -->

## What Changes

<!-- Bullets. Mark incompatible contract or data changes with **BREAKING**. -->

## Capabilities

### New Capabilities
- `<capability-path>`: <behaviour this capability owns>

### Modified Capabilities
<!-- Exact existing paths under openspec/specs/. Empty if no behaviour change. -->
- `<existing-capability>`: <behaviour that changes>

## Impact

<!-- Files/modules, contract versions, tables/queues, N-1 clients affected. -->

## Out of Scope

<!-- Explicitly name the repos/capacities this change must NOT touch, and the
     separate change each belongs to. Anything here is a governance failure. -->
