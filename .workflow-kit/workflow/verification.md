# Verification

## Check the change

For every change:

- Check successful behavior and relevant failure cases for every AC and
  applicable INV against current evidence.
- Run the mandatory project checks and the checks in your brief, including those
  that the risk level requires. Run them yourself, or rely on
  [CI that counts](#rely-on-recorded-evidence). Run a check locally if the
  project or your brief says so.
- Use the project's configured tools and locked dependencies.
- If the change affects something that people or programs use, say whether you
  ran the real app, command or API, and what you saw.

Implementers and fix workers also do these before handoff:

- Run lint and the tests that cover your change. For shared code, add the tests
  of the users most likely to break.
- Record
  [proof that new tests can fail](testing.md#show-that-a-test-can-fail).
- Run what CI cannot, such as the real app, or a migration in a throwaway copy.
- Leave full suites to CI if it runs them. Run any other needed suite in full on
  your final commit, and record the command and result.
- Self-review with the lens files that your role and brief name. For code, give
  the [job of each listed file](lenses/architecture.md#one-job-per-file) in your
  handoff.

At Critical, the separate verifier repeats both the full suite and the proof
that new tests can fail, using a throwaway copy for the proof.

Leave remote rechecks and status updates to the orchestrator.

## Judge each result

Follow these rules whenever you say whether a criterion or invariant is met:

- Judge each one as it is worded, and give its ID.
- **Pass:** current evidence shows the result.
- **Fail:** current evidence shows that it is not met.
- **Unverified:** evidence is missing, stale or inconclusive, or a pass is only
  claimed. Evidence for another revision is unverified unless
  [renew evidence](#renew-evidence) shows that it still applies.
- Give the evidence for each result, and the revision that it covers.
- If a result is not settled, run a check that would settle it. Do not run it if
  your assignment does not allow it, or if
  [rely on recorded evidence](#rely-on-recorded-evidence) says otherwise.
- A review verdict, an approval or a remark is not evidence for a result, unless
  the criterion asks for that person's judgment.
- Do not call a change done or ready while any result that this change must meet
  is fail or unverified. An unverified criterion that the agreed plan or issue
  assigns to a later pull request, or to a check after deployment, does not stop
  this change from being ready. Name it, and say where it will be checked.
- Name the revision that you assessed, and any uncommitted changes that you
  assessed with it.
- For each gap, name the next check.
- If you leave out an invariant as not applicable, say why.
- Flag a user story that has no criterion.

## Rely on recorded evidence

Passing CI is the evidence for the suites that it runs. The implementer's record
is the evidence that new tests can fail.

CI counts only if all of these are true:

- **Current head.** CI ran for the current head. If the base has moved since,
  the result must still apply under [renew evidence](#renew-evidence).
- **Every needed job passed.** A skipped, neutral, cancelled, pending or missing
  job is not evidence, even where GitHub accepts it.
- **Checks not weakened.** If the change edits CI or test selection, confirm
  that the expected tests ran.

If CI does not give the evidence:

- **A needed job was skipped or cancelled.** Run it in CI if you can.
- **CI cannot run a needed job, CI is absent, or CI does not cover a suite.**
  Whoever made the change runs that suite on the final commit, and records the
  command and result. Any reviewer then runs the checks most likely to expose a
  serious failure.

In all other cases, repeat a suite or proof only if its evidence is:

- missing
- from another revision
- apparently wrong, such as a test that failed for the wrong reason or changed
  after its proof

Repeat the smallest part that settles the doubt, and record why. Missing proof
without a reason is unverified. Return the change to the implementer before
review.

## Renew evidence

The orchestrator compares the assessed and current revisions, including the
base, dependencies and other relevant conditions:

- **The evidence still applies.** Keep the accepted work and its evidence.
  Record in the work record the source evidence, its revision and why it still
  applies.
- **Otherwise.** Reopen the [task](delegation.md#coordinate-assignments) and
  anything that depends on it.

Also:

- Below Critical, CI on the new commit and one fresh recheck renew the evidence
  after a fix. Mandatory checks and risk requirements still apply.
- Keep the work pending until the evidence covers every criterion and applicable
  invariant that this change must meet, at the current revision.
- Keep the work pending until required checks, reviews, human decisions and
  blocking findings are resolved. Report each blocker and its resolution.
