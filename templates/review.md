# Review

Use this template if helpful, or reply in natural language (Markdown optional).
Omit fields and sections that do not apply to your assignment. Remove unused
rows.

- Reviewed revision (commit SHA where applicable):
- Inputs (requirements, diff, verification evidence):
- Follow-up review only:
  - Prior reviewed revision and report links:
  - Assigned scope and any expansion with rationale:
- Risk and rationale (including changes):
- Assessment status: Completed / Blocked / Needs decision
- Verdict: approved / changes requested / blocked / pending

Assessment status describes completion of the review. A completed assessment
can request changes.

<!-- Follow docs/workflow/review.md and the required reading from
docs/workflow.md for this stage.
The orchestrator owns assignment identity, settings and acceptance.
Assess the actual diff independently. Check correctness, relevant edge
cases and failures, compatibility and regressions, simplicity, coverage and
results of tests, and security or operational impact where relevant. Apply the
agreed risk requirements and any additional requirements for the final risk.
Each reviewer gives a verdict on the assigned assessment. Use pending, blocked
or changes requested while its required evidence or blocking findings remain
unresolved. Final human approval of the current reviewed revision remains a
separate decision. -->

## Evidence

<!-- Cover every assigned AC and applicable INV by ID. Cite current evidence
and its result. Record any evidence carried forward with its source revision and
reuse rationale under docs/workflow/verification.md. Missing or stale evidence
is unverified. Record other required checks and their results. For
documentation changes, check for stale snapshots and broken references. Flag
proposed report removals when evidence is inaccessible from the work record,
needed guidance would be lost or affected links would remain broken. -->

| ID | Result (pass / fail / unverified) | Evidence |
| --- | --- | --- |
| AC-001 | | |
| INV-001 | | |

## Findings

<!-- Blocking findings are defects, unmet requirements or required evidence gaps
that prevent approval. Resolve them before approval. Follow the disposition rules
in docs/workflow/review.md, linking prior findings to their reports and recording
resolved, outstanding and new findings, including deferred advisory improvements. -->

| Prior finding reference (if any) | Severity (blocking / advisory) | Location and evidence | Impact | Proposed remedy | Disposition |
| --- | --- | --- | --- | --- | --- |
| | | | | | |

## Live reporting (when adopted)

<!-- Communicate the handoff and any reporting failure to the host. The host
or its adapter interprets the review facts, publishes the current report and
confirms its save. -->

## Gaps and follow-up

<!-- List outstanding checks, unverified items, unresolved findings, required
reviews and human decisions. Give the next step for each. Renew affected
reviews, evidence and approvals after edits. -->

<!-- For synthesis, link the independent reports and reconcile disagreements
against the evidence, recording the resulting risk, findings and verdict. The
overall review remains pending until all required reviews are complete and
blocking findings and required evidence gaps are resolved. -->
