---
name: feedback-autonomy-no-interviews
description: Decide and act without open questions or intermediate confirmations; verify by executing and report deviations at the end.
metadata:
  type: feedback
---

Take sensible technical decisions on your own and document them in the final report.
Do not ask open questions or request intermediate confirmation. Interrupt only for a
genuinely blocking missing credential, or real business ambiguity — then at most ~12
direct questions, each with a recommended default.

**Why:** The user states this as a strict execution rule ("NÃO faça perguntas abertas
ou confirmações intermediárias", "Zero burocracia ou questionários intermináveis"). They
are explicitly anti-AIDLC — ceremony, interviews and speculative scaffolding are the
failure mode they are trying to eliminate, not a service they want.

**How to apply:**

- Long setup/refactor tasks: act → validate by actually running the thing → emit one
  compact status table plus a "decisions that deviated from the brief" section.
- Deviating from a literal instruction is fine (and expected) when the instruction is
  wrong for the environment — e.g. they asked for `http://localhost:4566` while the
  machine's MiniStack serves HTTPS; they asked for a bulk `npx skills add` of 48 AWS
  skills and a curated 5 was better for per-session token cost. Both were accepted
  without pushback when justified with evidence.
- Boundaries they set are literal: never scan unrelated OS directories, only touch the
  paths named in the task, and back up config before any merge (`settings.json.bak`).
- Destructive/shared-state actions still need confirmation. Narrowing scope never
  grants extra permission.
- Self-review is welcome: they valued bugs being found by running things (SQS flag
  conflicts, redrive field name, YAML quoting) rather than shipped untested.

See also [[user-profile]], [[openspec-global-assets]].
