---
name: user-profile
description: Staff/platform engineer running multi-repo Spec-Driven Development with OpenSpec, Qwen Code CLI, DDD/SAGA on AWS and MiniStack local emulation.
metadata:
  type: user
---

Role and working style:

- Operates at staff/platform-engineer level: designs the **system** of work (schemas,
  gates, subagent teams, CLI tooling), not just the code. Frames requests as
  specifications with acceptance criteria.
- Toolchain: OpenSpec (2.5.0 on this machine), Qwen Code CLI (MCP servers, global
  skills, subagents), DDD + SAGA with OpenAPI 3.1 / AsyncAPI contracts, AWS emulated
  locally via MiniStack (`:4566`) in Docker.
- Stacks they route work to: Go, PHP/Laravel, Vue 2 **and** Vue 3, Svelte, Node/TS,
  mobile apps. Version-specific behaviour matters to them (e.g. no Composition API /
  Pinia in a Vue 2 repo, Svelte 4 stores vs Svelte 5 runes).
- Writes in Brazilian Portuguese; answer in Portuguese unless asked otherwise.
- Machines: main is a **Mac Studio M4**; also owns a **MacBook M1** (both arm64 macOS).
  Wants the whole Qwen/OpenSpec setup reproducible across both (see project memory
  `setup-migration`).
- Treats context as a hard budget: repeatedly optimizes for tokens-per-session,
  demands index-first reading, capped subagent reports (≤20 lines), no dead-file reads.
  Prefers a deterministic script/gate over a conversational process step.
- Comfortable with dense technical output; wants evidence (commands actually run and
  their results) rather than claims.
- For tutorials/guides they want the opposite of dense: a single happy path, didactic,
  explicit passo a passo, no customization variants (called the option-heavy original
  TUTORIAL.md "confuso"). Their own flow is simple; park advanced options in a separate
  reference doc.

See also [[feedback-autonomy-no-interviews]], [[openspec-global-assets]].
