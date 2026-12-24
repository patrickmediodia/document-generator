# Verification

## Check the change

For every change:

- Check successful behavior and relevant failure cases for every AC and
  applicable INV against current evidence.
- Run mandatory project checks and the checks in your brief, which include those
  the risk level requires.
- If the change affects something people or programs use, say whether you ran
  the real app, command or API, and what you saw.

By role:

- **Implementers and fix workers.** Before handoff, run lint and unit tests,
  record [proof that new tests can fail](testing.md#show-that-a-test-can-fail),
  and run what CI cannot, such as the real app, or a migration in a throwaway
  copy. Self-review with the lens files your role and brief name.
- **Verifiers.** Run the exact checks at the stated revision. Treat the
  implementer's evidence as claims to test. Report failures and gaps. Never fix
  them.

Leave remote rechecks and status updates to the orchestrator.

## Rely on recorded evidence

Passing CI is the evidence for the suites it runs. The implementer's record is
the evidence that [new tests can fail](testing.md#show-that-a-test-can-fail).

CI counts only if:

- **It ran for the current head.** GitHub pull request runs normally test the
  head merged with the base. If the base has moved since, decide whether the
  result still applies under [renew evidence](#renew-evidence).
- **Every job that runs a needed suite passed.** Skipped, neutral, cancelled,
  pending or missing jobs are not evidence, even where GitHub accepts them.
- **The checks were not weakened.** If the change edits CI or test selection,
  confirm that the expected tests ran.

If a needed job was skipped or cancelled, run it in CI if you can. Otherwise, or
if CI is absent or does not cover a suite, whoever made the change runs that
suite on the final commit and records the command and result. Any reviewer then
runs the checks most likely to expose a serious failure.

In all other cases, repeat a suite or proof only if its evidence has one of
these problems:

- It is missing.
- It belongs to another revision.
- It looks wrong, such as a test that failed for the wrong reason or changed
  after its proof.

Repeat the smallest part that settles the doubt, and record why. Missing proof
without a reason is unverified. Return it to the implementer before review.

At Critical, the separate verifier repeats both the suite and the proof, using a
throwaway copy for the proof.

## Renew evidence

Missing or stale evidence is unverified. The orchestrator keeps accepted work
and its evidence only if comparing the assessed and current revisions, including
the base, dependencies and other relevant conditions, shows that the evidence
still applies. Then:

- **If it still applies,** record the source evidence, its revision and the
  reason for reuse in the work record.
- **Otherwise,** [reopen the work](delegation.md#coordinate-assignments) and
  anything that depends on it.

Throughout:

- Renew checks, reviews and approvals affected by edits.
- Below Critical, CI on the new commit and one fresh recheck renew the evidence
  after a fix. Mandatory checks and risk requirements still apply.
- Confirm that the evidence together covers all agreed criteria and applicable
  invariants at the current revision.
- Keep work pending until required evidence, checks, reviews, human decisions
  and blocking findings are resolved. Report the blocker and resolution.
