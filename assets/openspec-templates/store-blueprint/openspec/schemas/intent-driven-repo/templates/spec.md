<!-- New capability only: keep ## Purpose (>=50 chars). For a delta on an
     existing capability, delete ## Purpose and copy the whole requirement
     block under MODIFIED. Use ONTOLOGY.yaml canonical terms; never a
     forbidden_synonyms word. Scenarios stay observable: no classes, no
     libraries, no steps. -->

## Purpose

<!-- What this capability is for, in 1-2 sentences. -->

## ADDED Requirements

### Requirement: <name>
The system SHALL <one observable behaviour, <=500 chars>.

#### Scenario: Happy path — <name>
- **GIVEN** <starting state and actor>
- **WHEN** <single trigger: request, event or command>
- **THEN** <observable outcome with concrete values>

#### Scenario: Idempotency — duplicate delivery
- **GIVEN** <same logical request/message already processed once>
- **WHEN** <the identical request or a redelivered message arrives again>
- **THEN** <outcome identical to the first, and exactly one persisted side effect>

#### Scenario: Contract limits — invalid or unauthorized input
- **GIVEN** <payload violating the contract, another tenant's resource, or a limit>
- **WHEN** <the request is made>
- **THEN** <specific rejection: status/code, error shape, nothing persisted>

#### Scenario: Partial failure — SAGA compensation
- **GIVEN** <step N of the flow succeeded and step N+1 fails>
- **WHEN** <retry budget or timeout is exhausted>
- **THEN** <compensation runs, state ends at <X>, message lands in <DLQ/none>>

<!-- If the requirement has no async, mutable or cross-system surface, replace
     the last two scenarios with one line: `N/A — read-only, no side effects`. -->

## MODIFIED Requirements

<!-- Full updated requirement blocks, headers matching openspec/specs exactly. -->

## REMOVED Requirements

<!-- Delete this section (and MODIFIED above) when unused: an empty
     `### Requirement:` placeholder fails `openspec validate --strict`. -->

### Requirement: <name>
**Reason**: <why this behaviour goes away>
**Migration**: <how callers/adapters adapt, which contract version replaces it>
