# Verification

## Check the change

See [Choosing tests](testing.md#where-to-start) when assessing evidence gaps.

Verify successful behavior and relevant failure cases and self-review every
AC and applicable INV against current evidence. Read the
[core review lenses](risk.md#select-review-lenses) for self-review.
Separate verification and recheck workers assess current evidence against the
agreed criteria and invariants, including relevant failure cases. Run
mandatory project checks and the checks required by the
[risk rules](risk.md#risk-levels). For remote
rechecks and status updates, follow the
[auto-merge safeguards](publication.md#auto-merge-safeguards).

## Renew evidence

Missing or stale evidence is unverified. The orchestrator preserves
previously accepted work and its evidence only when comparison of the assessed
and current revisions, including changes to the base, dependencies and other
conditions relevant to the evidence, establishes that it still applies. Record
the source evidence, its revision and the rationale for reuse in the work
record. Return accepted work with invalidated evidence, including affected
dependent work, to pending under the
[assignment coordination rules](delegation.md#coordinate-assignments).

Renew checks, reviews and approvals affected by edits. Confirm cumulative
coverage of all agreed criteria and applicable invariants at the current
revision. Mandatory checks and risk requirements continue to apply.
Route affected reviews to [review](review.md), reassess
[risk](risk.md#reassess-the-reviewed-change) and apply the
[final approval gate](approvals.md#final-approval) for the current revision.
Keep work pending until required evidence, checks, reviews, human decisions and
blocking findings are resolved. Report the blocker and resolution.
