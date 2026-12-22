# Publication

## Issue publication

Publish or update the issue (or existing work record without GitHub) and
confirm the recorded mandate and approval under the
[initial approval gate](approvals.md#initial-approval) before implementation.

## Pull requests

Link the plan and record changes, deviations, story-to-criterion mapping
and verification in the pull request or existing work record using
`.github/pull_request_template.md` when available.

Follow [work record requirements](artifacts.md#documentation-and-work-records).

Use issue references in non-default-branch PRs and reserve closing directives
for default-branch PRs. When merging into an integration branch, record the
completed child issues intended for eventual closure in the PR or work record.
Carry them forward into the final default-branch integration PR, together with
its own intended completed issues. Exclude partial, deferred and unrelated
work from the intended closing set.

## Auto-merge safeguards

Never enable or initiate auto-merge. When resuming an existing PR and before
any action that could satisfy merge requirements, confirm auto-merge is
disabled. This includes PR updates, branch pushes,
remote rechecks, status updates and merge actions. If auto-merge is enabled,
disable it within the approved authority before proceeding. Keep work pending
if its disabled state cannot be confirmed. Avoid merge commands that can enable
auto-merge implicitly, including `gh pr merge` on merge-queue branches if checks
are pending or become pending. Preserve repository merge requirements and keep
merge pending if no permitted path avoids auto-merge.

## Merge and closure

After confirming [final approval](approvals.md#final-approval) and meeting the
[auto-merge safeguards](#auto-merge-safeguards), follow these checks.

For GitHub pull requests, before merge compare the PR base with the repository's
current default branch. Determine the complete intended closing set from the
completed work and its record, independently of closing directives already in
the PR body. Include carried-forward completed child issues and the integration
PR's own intended completed issues. Use an empty set when no closures are
intended. Reconcile the intended set with GitHub's recognized closing issues in
both directions. Inspect GitHub's closing-issue links, for example with
`gh pr view <pr> --json baseRefName,closingIssuesReferences`. Matching keywords
in the PR body alone is insufficient. If required evidence is unavailable,
closures are missing or unexpected, or closures are intended on a non-default
base, report the problem. Keep merge pending until it is resolved and the checks
pass on recheck. Confirm the current PR head matches the approved revision
immediately before merge and use a revision-matching guard when supported
(for example, the `gh pr merge` flag `--match-head-commit <approved-sha>`).
Keep merge pending if the match cannot be confirmed.

After merge, confirm each intended issue is closed on GitHub before reporting
completion. Report any open or unverifiable issue and keep completion pending
until resolved.
