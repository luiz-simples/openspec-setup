## Context

<!-- Current state and constraints only. See proposal.md for motivation - do not restate it. -->

## Goals / Non-Goals

**Goals:**
- <outcome>

**Non-Goals:**
- <explicitly excluded, including other repos' work>

## Decisions

<!-- Numbered. Each: what was chosen, why over the alternative, which in-force ADR or ontology rule it honors. -->

## Contracts

<!-- Contracts exist here before any task is written. Point at store files, do not inline full specs. -->

| Kind | Store path | Version | Direction | Change |
|---|---|---|---|---|
| REST (OpenAPI 3.1) | `contracts/openapi/<file>` | `<vN>` | provides / consumes | <add endpoint / unchanged / expand> |
| Async (AsyncAPI, SQS/SNS) | `contracts/asyncapi/<file>` | `<vN>` | publishes / consumes | <topic, queue, DLQ, routing key> |

- Idempotency key carried in payloads/headers: `<field>`
- Event envelope conforms to `ONTOLOGY.yaml` `event_envelope`: yes / no (justify)
- Expand-and-contract plan (how N-1 clients keep working): <...>

## Idempotency

- Key: `<field>` — storage: `<table/bucket/attribute>` — dedup window: `<TTL>`
- Mechanism: `<conditional write / unique index / dedup table / SQS receive count>`
- Mutating endpoints covered: `<POST/PATCH list>`
- Retry after partial success: <observable behaviour>

## SAGA & Consistency

| Step | Action | Compensation | Timeout | Retry / backoff | Failure sink |
|---|---|---|---|---|---|
| 1 | <...> | <...> | <s> | <n × backoff> | `<DLQ>` |

- Ordering / duplicate delivery handling: <...>
- Poison message policy (max receive count, then DLQ): <...>
- Atomicity between DB write and publish: <transactional outbox / none, justify>

## Data & Migrations

- Tables/indexes/keys changed: <...>
- Backward compatibility with N-1 code: <column added nullable, no drop, no full-table lock>
- Deployment order and rollback: <...>
- DynamoDB access pattern + key design: <...>
- Redis usage (cache/lock) and TTL: <...>

## Observability

- `correlation_id` propagation: HTTP header `<name>` → event field `correlation_id` → consumer logs
- Structured JSON log fields: <...> ; PII excluded: <how>
- Metrics/alerts: <queue depth, DLQ, latency, failed compensation>

## Adversarial & Failure Modes

<!-- Filled during propose, attacked once by [adversarial-challenger] (spec-attack). One row per real risk. -->

| Failure mode | Concurrency / ordering risk | Mitigation in design |
|---|---|---|
| <duplicate delivery> | <lost update on X> | <conditional write + idempotency key> |

## Risks / Trade-offs

- [Risk] → Mitigation

## Migration Plan

<!-- Deploy steps, feature gates, rollback trigger. Local runs target MiniStack http://localhost:4566. -->

## Open Questions

<!-- Only genuinely deferrable unknowns, plus any in-force ADR worth revisiting. Delete if none. -->
