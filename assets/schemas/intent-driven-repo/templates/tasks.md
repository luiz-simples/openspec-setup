<!-- Every task: `- [ ] X.Y [agent-name] action -> verify: evidence`.
     The agent tag is mandatory; it is the subagent that executes the task.
     All paths stay inside proposal.md `target_repo`. Never merge the groups. -->

## 1. Contract validation and local infra

- [ ] 1.1 [contract-guardian] Validate the OpenAPI/AsyncAPI files in `contract_refs` (lint + parse) and confirm version/dir/compatibility against `openspec/CONTRACTS_REGISTRY.md` -> verify: `npx -y @apidevtools/swagger-cli validate <file>` and `asyncapi validate <file>` exit 0 and the registry row matches
- [ ] 1.2 [contract-guardian] Freeze the event envelope and idempotency key used by this change -> verify: sample payloads in `contracts/asyncapi/` parse and carry every `ONTOLOGY.yaml` `event_envelope` field
- [ ] 1.3 [ministack-qa-runner] Start MiniStack and provision local resources -> verify: `docker compose -f docker-compose.ministack.yml up -d` then `curl -sf localhost:4566/_ministack/health` and `./openspec/scripts/init-local-aws.sh` both succeed
- [ ] 1.4 [data-migration-specialist] Create local schema/migration + idempotency and outbox structures -> verify: migration applies on a fresh MiniStack Postgres/DynamoDB and `N-1` code still starts

## 2. Domain unit tests (fast, no I/O)

- [ ] 2.1 [<stack>-specialist] Write failing unit tests for each rule in the spec's happy-path and contract-limit scenarios -> verify: targeted test run fails for the expected reason, no network or AWS client touched
- [ ] 2.2 [<stack>-specialist] Write failing unit tests for idempotency and compensation decision logic -> verify: same-input-twice and partial-failure cases assert on returned state
- [ ] 2.3 [<stack>-specialist] Implement domain code until group 2 is green -> verify: `unit` test command passes with domain coverage of the listed rules

## 3. Implementation + real integration against MiniStack

- [ ] 3.1 [<stack>-specialist] Wire adapters (repository, publisher, HTTP/queue handlers) with endpoints pointed at `http://localhost:4566` -> verify: `AWS_ENDPOINT_URL`, `AWS_ACCESS_KEY_ID=test`, `AWS_SECRET_ACCESS_KEY=test`, `AWS_DEFAULT_REGION=us-east-1` are the only AWS config used
- [ ] 3.2 [ministack-qa-runner] Integration tests: real SQS/SNS delivery, S3 objects, DynamoDB items, Postgres rows, Redis keys -> verify: assertions read back the stored state and message bodies, not just a 2xx
- [ ] 3.3 [ministack-qa-runner] API contract tests against the frozen OpenAPI document -> verify: every new/changed operation is covered; response schema validation passes
- [ ] 3.4 [security-reviewer] Review the new external surface (authz, BOLA/IDOR, validation, PII, secrets, least-privilege IAM) -> verify: findings closed or explicitly accepted in this file

## 4. Acceptance tests (1:1 with spec scenarios) and static gates

- [ ] 4.1 [<stack>-specialist] Map every `#### Scenario:` in `specs/**/spec.md` to one acceptance test, tagged with the scenario name -> verify: a scenario-to-test table has no unmapped row
- [ ] 4.2 [ministack-qa-runner] Run the acceptance suite end to end on MiniStack -> verify: all scenarios pass, including duplicate-delivery and compensation
- [ ] 4.3 [<stack>-specialist] Lint, format and typecheck the touched modules -> verify: linter, typecheck and build exit 0
- [ ] 4.4 [spec-compliance-auditor] Confirm 1:1 traceability spec ↔ passing test and refresh `SPEC_INDEX.md`/`CONTRACTS_REGISTRY.md` -> verify: `rebuild_spec_index.py` reports no drift and traceability table is complete

## 5. Adversarial closure

- [ ] 5.1 [adversarial-challenger] Audit test authenticity: no mock of the system under test, no SDK mock where MiniStack integration was required, assertions prove the side effect, real double-send idempotency proof, no swallowed errors -> verify: severity-filtered findings `[BLOCKER]`/`[HIGH]` resolved or `ADVERSARIAL_CHECK: CLEAN`
- [ ] 5.2 [ministack-qa-runner] Execute adversarial scenarios against MiniStack: duplicate delivery, out-of-order events, invalid payloads, poison message → DLQ, consumer crash mid-SAGA -> verify: observed outcomes match the spec's failure scenarios

## Workflow follow-up

- `python3 openspec/scripts/validate_governance.py <change>` — scope, ontology and breaking-change gate.
- `python3 openspec/scripts/rebuild_spec_index.py` — refresh `SPEC_INDEX.md`, `CONTRACTS_REGISTRY.md`, `ADR_INDEX.md`.
- `openspec validate <change> --type change --strict`.
- Archive after review; keep active specs consolidated to current state.
