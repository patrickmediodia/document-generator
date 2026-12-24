# Planning

## Research

Before proposing a plan, research best practices in relevant industry leaders'
official documentation:

- Choose sources with authority over the technology or practice, such as
  maintainers or standards bodies, and guidance for the versions in use.
- Supplement official sources as needed.
- Scale the research to complexity, risk and uncertainty. One authoritative
  official source may be enough for a routine change.

In your handoff and the draft [Change 1](publication.md#new-issues):

- Link the guidance, give applicable versions and explain how it applies.
- Record decisions and rationale, including why you adopted, adapted or declined
  guidance, including guidance for incompatible versions.
- Distinguish documented findings, local evidence and recommendations.
- If research is blocked or finds nothing relevant, record what you tried and
  any gaps. Mark unsupported assumptions as unverified.

Propose the design that best fits the requirements, constraints and known future
needs, which are approved or measured, not speculative:

- For material decisions, compare viable alternatives on risk, failure handling,
  reversibility and maintenance cost.
- Prefer the simpler option unless a concrete need justifies added complexity.
- Explain material trade-offs and compatibility constraints.

### Reuse or implement locally

Before adding a dependency or writing new code, check whether project code, the
standard library or existing dependencies already meet the need. Prefer a
trusted, established library when it fits the requirements and reduces risk or
upkeep. Choose a small local implementation when it fits better or is simpler to
maintain.

For a new library, weigh its provenance, maintenance, license, compatibility,
security and transitive dependencies in proportion to the risk. Popularity alone
cannot establish trust. Explain material trade-offs in the
[change comment](publication.md#issue-body-and-comments).

## Draft the plan

Draft the issue and plan using `.github/ISSUE_TEMPLATE/task.md` when available,
together with [Change 1](publication.md#new-issues). Include:

- Scope, stories (US), testable criteria (AC), relevant failure cases and
  applicable invariants (INV)
- Stable IDs
- Steps, checks, reviews and human decisions
- For each task, its objective, role, dependencies and expected evidence. Tasks
  set outcomes, not steps

Propose a [risk level](risk.md#risk-levels) with its rationale and say why the
next level up does not apply. Identify the
[review lenses and assignments](risk.md#select-review-lenses). At Critical, name
who assesses migration and rollback.

## Check the plan

Before seeking approval, the orchestrator checks the research evidence and
decisions and returns incomplete plans to the planner. Keep work pending while
required evidence or decisions are unresolved. Reporting a gap does not verify
an unsupported claim.
