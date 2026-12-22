# Planning

## Research

Whether using the dispatch template or dispatching directly, explicitly instruct
every planning sub-agent to research best practices in relevant industry leaders'
official documentation before proposing every plan. Choose sources with
authority over the technology or practice, such as maintainers or standards
bodies, and consult guidance for the versions in use. Supplement official
sources as needed. Scale research depth to complexity, risk and uncertainty.
A focused check of one authoritative official source may suffice for routine
changes.

Require the planning handoff and work record to link consulted guidance,
identify applicable versions where relevant, explain how findings apply to the
project and record decisions and rationale. Distinguish documented findings,
local evidence (if any) and recommendations. For material decisions, compare
viable alternatives, explain trade-offs and compatibility constraints, and
explain why guidance was adopted, adapted or declined, including guidance for
incompatible versions. If research is blocked or no relevant guidance is found,
record attempted lookups and gaps and flag unsupported assumptions as
unverified. Project rules, host restrictions and human approval requirements
still apply.

### Reuse or implement locally

Before adding a dependency or writing new code, check whether project code,
the standard library or existing dependencies already meet the need.
Prefer a trusted, established library when it fits the requirements and
reduces risk or upkeep. Choose a small local implementation when it fits
better or is simpler to maintain.

For a new library, weigh its provenance, maintenance, license, compatibility,
security and the cost of transitive dependencies in proportion to the risk.
Popularity alone cannot establish trust. Explain material trade-offs in the plan.

## Draft the plan

Draft the issue and plan using `.github/ISSUE_TEMPLATE/task.md` when
available. Include scope, stories (US), testable criteria (AC), relevant failure
cases, applicable invariants (INV), stable IDs, risk rationale, steps, checks,
reviews and human decisions.

See [Choosing tests](testing.md#where-to-start) to match checks to likely
failures.

Assess risk using the [risk rules](risk.md#risk-levels). Identify the
[required review lenses and assignments](risk.md#select-review-lenses) and
record the selection rationale in the plan.

## Check the plan

The orchestrator checks the research evidence and decisions before seeking
approval, returns incomplete plans to the planner and keeps work pending while
required evidence or decisions remain unresolved. Reporting a gap leaves
unsupported claims unverified.

The [initial approval gate](approvals.md#initial-approval) follows a complete
plan.
