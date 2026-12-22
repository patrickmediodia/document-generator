# Review

## Independent and specialist review

Give reviewers the agreed criteria, actual diff, revision and evidence.
Independently assess the change in context for correctness, maintainability,
relevant failures and edge cases, compatibility, regressions, simplicity,
tests and applicable security or operational risks. Follow the
[artifact rules](artifacts.md) for documentation changes. Return a verdict
(approved, changes requested, blocked or pending), findings and current
evidence for each assigned AC and applicable INV. Identify pass, fail or
unverified results and their supporting evidence. Include blocking and
advisory findings with evidence, remedies and dispositions, plus risk
rationale and any changes. Withhold an approving verdict while required
evidence or blocking findings remain unresolved. Keep independent reviews
separate from implementer self-review.

## Review scope

Cover the entire proposed change in the initial review across the required
review assignments. Make follow-up reviews incremental by default. Across
the required assignments, review all changes since the prior reviewed
revision in context, outstanding findings, affected dependencies, criteria
and invariants, potential regressions and invalidated evidence. Preserve
unaffected accepted work under the
[evidence renewal rules](verification.md#renew-evidence).

Reviewers identify wider effects, new findings or risks that justify scope
expansion and explain why. The orchestrator expands the affected assignments.
Return to full review if the prior review baseline is missing or unreliable,
or the impact cannot be bounded.

## Synthesis and review disposition

Use a separate synthesis worker to reconcile findings when several reviewers
are required. Record dispositions with the review results, following the
[risk reassessment records](risk.md#reassess-the-reviewed-change).
Link previous findings to their reports and track their dispositions through
each review cycle. Close findings when fixes are verified, retain unresolved
findings and reopen resolved findings only with new evidence. Address or
escalate newly discovered blocking findings even outside the assigned scope.
Record unrelated advisory improvements as follow-up work without blocking
the current change.

Resolve blocking findings through assigned fixes and
[rechecks](verification.md#renew-evidence). Reassess
[risk](risk.md#reassess-the-reviewed-change) and apply the
[final approval gate](approvals.md#final-approval) when the required checks and
reviews pass.
