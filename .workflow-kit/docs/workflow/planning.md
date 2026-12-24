# Planning

## Research

Before proposing a plan, research best practices in relevant industry leaders'
official documentation. Choose sources with authority over the technology or
practice, such as maintainers or standards bodies, and use guidance for the
versions in use. Supplement official sources as needed. Scale the research to
complexity, risk and uncertainty. One authoritative official source may be
enough for a routine change.

In your handoff and the draft [Change 1](publication.md#new-issues), link the
guidance, identify applicable versions, explain how it applies and record
decisions and rationale. Distinguish documented findings, local evidence and
recommendations. Explain why you adopted, adapted or declined guidance,
including guidance for incompatible versions. If research is blocked or finds
nothing relevant, record what you tried and any gaps, and mark unsupported
assumptions as unverified. Project rules, host restrictions and human approval
requirements still apply.

Propose the design that best fits the requirements, constraints and known
future needs. For material decisions, compare viable alternatives on risk,
failure handling, reversibility and maintenance cost. Justify added complexity
by a concrete need, and prefer the simpler option when alternatives are
otherwise comparable. Known future needs are approved or measured, not
speculative. Explain material trade-offs and compatibility constraints.

### Reuse or implement locally

Before adding a dependency or writing new code, check whether project code,
the standard library or existing dependencies already meet the need.
Prefer a trusted, established library when it fits the requirements and
reduces risk or upkeep. Choose a small local implementation when it fits
better or is simpler to maintain.

For a new library, weigh its provenance, maintenance, license, compatibility,
security and the cost of transitive dependencies in proportion to the risk.
Popularity alone cannot establish trust. Explain material trade-offs in the
[change comment](publication.md#issue-body-and-comments).

## Draft the plan

Draft the issue and plan using `.github/ISSUE_TEMPLATE/task.md` when
available. Include scope, stories (US), testable criteria (AC), relevant failure
cases, applicable invariants (INV), stable IDs, risk rationale, steps, checks,
reviews and human decisions. Draft
[Change 1](publication.md#new-issues) with it. For each task, give its
objective, role, dependencies and expected evidence.

See [Choosing tests](testing.md#where-to-start) to match checks to likely
failures.

Propose a risk level using the [risk rules](risk.md#risk-levels) and say why
the next level up does not apply. Identify the
[required review lenses and assignments](risk.md#select-review-lenses) and
record why each was selected or excluded. At Elevated and Critical, name who
assesses migration and rollback.

## Check the plan

The orchestrator checks the research evidence and decisions before seeking
approval, returns incomplete plans to the planner and keeps work pending while
required evidence or decisions remain unresolved. Reporting a gap leaves
unsupported claims unverified.

The [initial approval gate](approvals.md#initial-approval) follows a complete
plan.
