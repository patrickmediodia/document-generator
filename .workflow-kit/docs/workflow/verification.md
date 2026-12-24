# Verification

## Check the change

See [Choosing tests](testing.md#where-to-start) when assessing evidence gaps.

Check successful behavior and relevant failure cases for every AC and applicable
INV against current evidence. Run mandatory project checks and the checks in
your brief, which include those the risk level requires. If the change affects
something people or programs use, say whether you ran the real app, command or
API, and what you saw.

- **Implementers and fix workers.** Self-review with the lens files your role
  and brief name.
- **Verifiers and recheck workers.** Run the exact checks at the stated
  revision. Treat the implementer's evidence as claims to test. Report failures
  and gaps. Never fix them.

Leave remote rechecks and status updates to the publisher, who follows the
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
