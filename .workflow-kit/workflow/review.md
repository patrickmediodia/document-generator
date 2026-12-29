# Review

## Independent and specialist review

Challenge the actual change in context, starting from your lenses:

- Look for concrete counterexamples and their consequences.
- Follow material findings outside your lenses too.
- Leave the working files unchanged.
- In documentation changes, look for stale snapshots and broken references.
- Flag a removed report whose evidence is not in the work record, or whose
  guidance is still needed.
- Check changed documentation and the pull request text against
  [Writing](artifacts.md#writing). Report style-only problems together, as one
  advisory finding.
- Ask for another reviewer or verifier only for a risk that you cannot assess,
  and name that risk.

A finding is blocking if any of these is true:

- It breaks a criterion or invariant.
- Required evidence is missing.
- The change introduces a defect, a false statement or a security or data risk.
- The change gives a code file
  [several jobs](lenses/architecture.md#one-job-per-file).
- The change adds a comment that a code change would make
  [unnecessary](lenses/architecture.md#comments-in-code).
- Text hides a decision, cost, risk or irreversible step from the approver.

Every other finding is advisory.

Return:

- A verdict: approved, changes requested, blocked or pending.
  - **Changes requested:** a blocking finding other than missing evidence is
    open. This applies even if evidence, lens files or assignments are missing
    too. List what is missing.
  - **Pending:** there is no such finding, but current required evidence, lens
    files or assignments are missing.
  - **Approved:** never while required evidence or a blocking finding is
    unresolved.
- Pass, fail or unverified, with current evidence, for each assigned AC and
  applicable INV
- For code, with the architecture lens, the
  [job of each listed file](lenses/architecture.md#one-job-per-file)
- Blocking and advisory findings, with evidence, remedies and dispositions
- The risk rationale and any change to it
- What you ran, what you relied on and what remains unverified

## Review scope

The first review covers the whole change across the required assignments.

For a [feature branch](publication.md#feature-branches)'s final pull request,
review how the parts work together, updates from `main` or an earlier milestone,
conflict resolutions and unreviewed changes. Reuse ticket reviews that still
apply.

A follow-up review covers, in context:

- all changes since the prior reviewed revision
- open findings and [invalidated evidence](verification.md#renew-evidence)
- affected dependencies, criteria and invariants
- potential regressions

In a follow-up review:

- Whatever your verdict, say whether any change goes beyond fixing findings. If
  one does, say that it cancels an
  [early approval](approvals.md#final-approval).
- Do a full review instead if the prior baseline is missing or unreliable, or
  the impact cannot be bounded.

When the scope may need to grow:

- A reviewer who needs a wider scope or another lens says which effect, finding
  or risk justifies it.
- The orchestrator then expands the assignments. At Critical, it gives each new
  lens a fresh reviewer.
- The reviewer for a new lens also reviews the relevant initial scope, unless
  accepted evidence already covers it.

## Synthesis and review disposition

Whoever combines the reports follows this section.

- Read the full reports, and keep each finding's source.
- Check that the reports cover every required lens. Identify gaps and
  interactions.
- A synthesizer may dismiss or downgrade a blocking finding only with evidence
  that disproves it. An orchestrator that combines reports cannot.
- Settle disagreements against the evidence, and report those that you cannot
  settle.
- Pass on every risk flag.
- Give the risk and a verdict: approved, changes requested, blocked or pending.
  - **Changes requested:** a blocking finding other than missing evidence is
    open. This applies even if evidence, lens files or assignments are missing
    too. List what is missing.
  - **Pending:** there is no such finding, but current required evidence, lens
    files, assignments or, for a synthesis, required reviews are missing.
  - **Approved:** never while required evidence, a required review or a blocking
    finding is unresolved.
- Record dispositions with the results, and link each earlier finding to its
  report.
- Close a finding when its fix is verified. Reopen it only with new evidence.
- Address or escalate new blocking findings, even outside the assigned scope.

Resolve blocking findings through assigned fixes and
[rechecks](verification.md#renew-evidence).

For advisory findings:

- Before the final approval request or merge, fix every one that is worth fixing
  and within the approved scope, without asking. Fix them with any blocking
  ones, so that one recheck covers all. Drop those not worth fixing.
- After that recheck, fix only blocking findings, and drop new advisory ones.
- List what was fixed and dropped, with reasons, in the final approval request,
  or in the report after a merge that was
  [approved early](approvals.md#final-approval).
- If a finding is worth fixing but the fix changes the scope, a criterion or an
  invariant, ask the human before you fix or drop it. Do not merge until they
  answer.

Report unrelated defects to the human instead of fixing them.
