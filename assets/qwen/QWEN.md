# Global rules — every project on this machine

## Spec-driven work

When a project has an `openspec/` directory or an `openspec/config.yaml` pointer,
use the installed OpenSpec skills (`openspec-propose`, `openspec-apply-change`,
`openspec-archive-change`, …) and the project's schema instead of ad-hoc plans.
Resolve the effective root with `openspec context --json` and treat
`planningHome.root` as the only OpenSpec path.

## Strict directory isolation

Read and write only inside the current working directory plus the registered
OpenSpec root. Never traverse `../` to look at another repository, never list or
search outside the workspace to satisfy curiosity, and never read files under a
home directory that the task did not name. If an answer lives elsewhere, ask for
the path.

## Token hygiene

- Read `openspec/SPEC_INDEX.md`, `openspec/CONTRACTS_REGISTRY.md` and
  `openspec/ADR_INDEX.md` before opening any spec, contract or ADR — then open
  only the rows that match the domain in play.
- Never read `openspec/specs/**` in bulk and never read
  `openspec/changes/archive/**` unless the user explicitly asks for history.
  Active specs hold current state only.
- Broad greps, log tails and test runs go to a subagent; ask it for a summary, not
  the dump. Cap returned reports at 20 lines unless asked for more.
- Before proposing, read `openspec/ontology/ONTOLOGY.yaml` and `openspec/ADR_INDEX.md`
  and honour them exactly: canonical names, value conventions, state machines,
  event envelope, in-force decisions.

## Tools

- `context7` MCP for any external library, framework or SDK: fetch the API of the
  version pinned in the project manifest rather than recalling a deprecated signature.
- `aws-mcp` MCP for AWS architecture, IAM, limits and best practice.
- Local AWS execution always targets MiniStack: source
  `~/.openspec-templates/ministack.env` (this machine's instance serves TLS on
  `:4566`; plain `http://` will time out), with `AWS_ACCESS_KEY_ID=test`,
  `AWS_SECRET_ACCESS_KEY=test`, `AWS_DEFAULT_REGION=us-east-1`. Automated tests
  never point at real AWS.
- Skills named here are references, not invitations: never auto-invoke `grill-me`
  or run long discovery interviews.

## Engineering flow

- One OpenSpec change = one repository = one bounded context, declared in the
  proposal's `## Scope` block (`target_repo`, `domain`, `contract_refs`,
  `blast_radius: single-repo`). Cross-repo work becomes separate changes linked
  through a contract.
- Contracts before code; `GIVEN/WHEN/THEN` scenarios cover happy path,
  idempotency, contract limits and SAGA compensation; tasks are test-first and
  each one carries a `[agent-name]` tag and a `verify:` clause.
- Main session is a dispatcher: delegate a task to the tagged subagent, take back
  a short structured report, and only then mark the task done — never before the
  evidence exists.
- Run `python3 openspec/scripts/validate_governance.py <change>` before apply and
  archive, and `python3 openspec/scripts/rebuild_spec_index.py` after any change
  to specs, contracts or ADRs.
- No ceremony: if the intent is clear, produce the artifacts in one pass. If
  blocked by real ambiguity, ask at most 12 direct questions with recommended
  defaults, then proceed.
- Adversarial review is single-pass and severity-filtered: `[BLOCKER]`/`[HIGH]`
  only, no debate loops, `ADVERSARIAL_CHECK: CLEAN` when there is nothing real.

## Safety

Destructive or shared-state actions (deleting files outside the task, force
pushes, dropping databases, real cloud writes, messaging other people) still
require explicit confirmation. These rules narrow scope; they never widen
permissions.
