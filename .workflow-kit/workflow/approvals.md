# Approvals

## Initial approval

At every risk level, obtain explicit designated human approval of the issue
draft and plan before creating the issue. Approval covers the exact text shown
to the human:

- Finish editing before asking.
- Whoever publishes may fill only marked links, IDs and results copied from the
  named reports.
- After approval, changing the wording of a criterion, invariant or the scope
  needs the human's agreement.

After approval:

1. Record the approver and approved mandate in the issue.
2. Confirm the published issue, including the approval, before implementation.

For an existing issue, confirm that a recorded approval covers the current
mandate, or obtain one and confirm its recording.

Without GitHub, do the same in the existing work record.

A [Lightweight change](README.md#short-path-for-lightweight-changes) needs
approval of a short plan, but no issue. Its pull request or work record holds
the plan and approvals.

## Changes after approval

After initial approval, carry out or dispatch the remaining authorized in-scope
steps without asking again. These include creating and updating the issue, work
record and pull request, implementation, verification, reviews, fixes, rechecks,
issue-branch pushes and minor in-scope plan edits.

- Record plan changes in the issue or existing work record, following
  [issue body and comments](publication.md#issue-body-and-comments), and confirm
  them before proceeding.
- For material changes beyond the approved mandate, return to
  [planning](planning.md), [risk assessment](risk.md) and initial approval. If
  only the risk rating differs, follow
  [reassess the reviewed change](risk.md#reassess-the-reviewed-change).
- Pause when scope or authority is unclear.
- If required approval is missing, or a required recording or publication fails
  or cannot be confirmed, keep work pending and report the blocker.
- Follow host and managed restrictions and stronger project rules.
- Obtain explicit human approval for irreversible actions. Setup, releases and
  publication outside the approved change keep their own approval requirements.

## Final approval

After required checks and reviews pass, obtain explicit designated human final
approval for the current reviewed revision. Initial approval, passing checks and
review verdicts cannot substitute for it.

Before merging or accepting the change:

1. Record the approver and covered revision.
2. Confirm the record in the pull request or existing work record.

If the revision changes, renew affected checks and reviews and obtain fresh
final approval.

A human may approve a revision earlier, on condition that its checks and reviews
pass. A new commit or a blocking finding cancels that approval.
If the review finds only advisory issues, the approval still stands. Merge, then
list each one with its consequence and a recommendation to follow up or drop, and
record what the human decides.

Apart from such an early approval, a message sent before the human saw the
request is not an answer to it.

## Approve several steps at once

One reply can approve several steps, such as "merge, tag and publish if the
checks pass". The request must name each step in order and, for each:

- its exact target
- any text to be published
- the checks that must pass before it

Record the request and reply before starting. A step that was not named is not
approved.

Stop and ask again before the next step if:

- the approved head changed, or the merge added more than the approved diff
- a named check failed, was skipped or cannot be confirmed
- a target, version or text to be published changed
- an earlier step failed or its result cannot be confirmed

If a step fails after the merge, ask whether to revert or fix forward.

A commit created by the approved merge may be filled in as a result. At
Critical, approve each irreversible action separately.
