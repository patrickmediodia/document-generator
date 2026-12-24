# Review

## Independent and specialist review

Select lenses and reviewer assignments according to the
[risk rules](risk.md#select-review-lenses). Give each reviewer the agreed
criteria and invariants, actual diff, revision, relevant dependencies,
project constraints, risk rationale, verification evidence and paths to the
assigned lens files. Each reviewer reads this section and only its assigned
lens files, plus anything those files or the brief require. For the Critical
holistic review, assign all selected lens files and focus on their interactions
and gaps between assessments.

Independently challenge the change in context using the assigned lenses.
Treat their investigation techniques and failure scenarios as starting
points for investigating the actual change. Seek concrete counterexamples
and assess their consequences. Investigate material findings outside the
assigned lens when discovered. A review with supported passing evidence
and no findings is valid. For documentation changes, check for stale snapshots
and broken references. Flag any removed report whose evidence is not accessible
from the work record or whose guidance is still needed. Return a verdict
(approved, changes requested, blocked or pending), findings and current
evidence for each assigned AC and applicable INV. Identify pass, fail or
unverified results and their supporting evidence. Include blocking and advisory
findings with evidence, remedies and dispositions, plus risk rationale and any
changes. Withhold an approving verdict while required evidence or blocking
findings remain unresolved. Do not give reviewers the implementer's self-review
conclusions. Label any focus notes as starting points, not limits. Keep
reviewers' current conclusions and findings separate until synthesis. Provide
prior review reports as needed for incremental follow-up, with affected
findings and evidence.

At Standard, the core reviewer reads the diff, then runs the checks most likely
to expose a serious failure unless current CI covers them. Report what you ran,
what you relied on and what remains unverified. Leave the working files
unchanged.

Flag any sign that the risk level is too low.

Keep the review gate pending when required lens files, assignments or
current evidence are missing.

## Review scope

Cover the entire proposed change in the initial review across the required
review assignments. Make follow-up reviews incremental by default. Across
the required assignments, review all changes since the prior reviewed
revision in context, outstanding findings, affected dependencies, criteria
and invariants, potential regressions and invalidated evidence. Preserve
unaffected accepted work under the
[evidence renewal rules](verification.md#renew-evidence).

Reviewers identify wider effects, new findings or risks that justify scope
expansion or another lens and explain why. The orchestrator reassesses
selection, expands the affected assignments and assigns fresh reviewers for
newly required lenses. Review the initial scope relevant to a newly required
lens unless existing accepted evidence establishes coverage under the
[evidence renewal rules](verification.md#renew-evidence).
Return to full review if the prior review baseline is missing or unreliable,
or the impact cannot be bounded.

## Synthesis and review disposition

Use a separate synthesis worker to reconcile findings when several reviewers
are required. Read the full reports and keep each finding's source. Do not
dismiss or downgrade a blocking finding without evidence that disproves it.
Report unsettled disagreements and pass on every risk flag. Check cumulative
coverage of all required lens assignments and identify gaps or interactions in
the independent reports. Record dispositions with the review results, following
the [risk reassessment records](risk.md#reassess-the-reviewed-change). Link
previous findings to their reports and track their dispositions through each
review cycle. Close findings when fixes are verified, retain unresolved
findings and reopen resolved findings only with new evidence. Address or
escalate newly discovered blocking findings even outside the assigned scope.
Record unrelated advisory improvements as follow-up work without blocking the
current change.

Resolve blocking findings through assigned fixes and
[rechecks](verification.md#renew-evidence). Reassess
[risk](risk.md#reassess-the-reviewed-change) and apply the
[final approval gate](approvals.md#final-approval) when the required checks and
reviews pass.
