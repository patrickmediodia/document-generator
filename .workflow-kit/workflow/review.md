# Review

## Independent and specialist review

Below Critical, rate the diff first, under the
[risk rules](risk.md#reassess-the-reviewed-change). Flag any sign that the risk
level is too low.

Challenge the actual change in context, using the assigned lenses as starting
points:

- Seek concrete counterexamples and assess their consequences.
- Investigate material findings outside your lenses too.
- For documentation changes, check for stale snapshots and broken references.
- Flag any removed report whose evidence is not accessible from the work record
  or whose guidance is still needed.

The Critical holistic review is assigned all selected lens files. It focuses on
their interactions and gaps between assessments.

During the review:

- Use [CI and recorded proof](verification.md#rely-on-recorded-evidence) instead
  of repeating them.
- At Elevated, run the most important check that CI cannot, in a throwaway copy.
- Checks a reviewer runs are part of the review.
- Ask for another reviewer or verifier only for a risk you cannot assess, and
  name it.
- Leave the working files unchanged.

A finding is blocking if any of these is true:

- It breaks a criterion or invariant.
- Required evidence is missing.
- The change introduces a defect, a false statement or a security or data risk.

Other findings are advisory.

Return:

- A verdict: approved, changes requested, blocked or pending. Do not approve
  while required evidence or blocking findings are unresolved
- Pass, fail or unverified, with current evidence, for each assigned AC and
  applicable INV
- Blocking and advisory findings with evidence, remedies and dispositions.
  Having none is valid if evidence supports a pass
- The risk rationale and any change to it
- What you ran, what you relied on and what remains unverified

Keep the review gate pending when required lens files, assignments or current
evidence are missing.

## Review scope

The initial review covers the entire proposed change across the required
assignments. Follow-up reviews are incremental by default. Across the required
assignments, they cover, in context:

- All changes since the prior reviewed revision
- Outstanding findings and invalidated evidence
- Affected dependencies, criteria and invariants
- Potential regressions

Keep unaffected accepted work under the
[evidence renewal rules](verification.md#renew-evidence).

When the scope may need to grow:

- Reviewers explain any wider effect, finding or risk that justifies more scope
  or another lens.
- The orchestrator reassesses selection, expands the affected assignments and,
  at Critical, assigns fresh reviewers for newly required lenses.
- Review the initial scope relevant to a new lens unless accepted evidence
  already covers it under the same renewal rules.

Return to full review if the prior baseline is missing or unreliable, or the
impact cannot be bounded.

## Synthesis and review disposition

This section applies to whoever combines the reports, under
[when to use each worker](delegation.md#when-to-use-each-worker).

- Read the full reports and keep each finding's source.
- A synthesizer may dismiss or downgrade a blocking finding only with evidence
  that disproves it.
- Report unsettled disagreements and pass on every risk flag.
- Check that the reports together cover all required lens assignments. Identify
  gaps and interactions.
- Record dispositions with the review results. Link previous findings to their
  reports and track them through each review cycle.
- Close findings when fixes are verified. Reopen them only with new evidence.
- Address or escalate new blocking findings, even outside the assigned scope.

Resolve blocking findings through assigned fixes and
[rechecks](verification.md#renew-evidence).

If blocking findings already need a new commit, ask the human about the advisory
findings then, so that one recheck covers every fix.

Once a review approves, leave the revision unchanged. If an
[early approval](approvals.md#final-approval) still stands, follow that section.
Otherwise, for each advisory finding:

1. In the final approval request, list it with its consequence and a
   recommendation: fix now, follow up or drop, with the reason.
2. Record what the human decides.
3. Fix it before merge only if the human asks, after saying that it needs a new
   commit, recheck and CI run.
