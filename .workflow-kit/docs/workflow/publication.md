# Publication

## Issue publication

Publish or update the issue (or existing work record without GitHub),
following [issue body and comments](#issue-body-and-comments), and
confirm the recorded mandate and approval under the
[initial approval gate](approvals.md#initial-approval) before implementation.

## Issue body and comments

The issue body states what is true now. Comments log how it got there. Without
GitHub, split the work record the same way. Older tickets can keep their
current approach.

### What goes where

- **Body.** Status (stage, approvals, pull request, latest change),
  requirements, scope, risk and plan. Give each decision in effect one short
  sentence and a link to its comment.
- **Comments.** Changes, reasons, research, approvals, verification results and
  review summaries. Correct a comment by posting another that links back.
- **Never.** Credentials in any record, or private host or session data in
  anything public. If posted, revoke credentials and remove every copy,
  including edit history.

### Change the body

Get any required [approval](approvals.md), then:

1. Post a short comment titled "Change N: what changed" with the before, after,
   reason, approval and anything superseded. Quote criteria and invariants
   exactly. Put long details, and the previous body if the plan is fully
   replaced, in `<details>`.
2. Reread the live body. If the "before" text changed, post a corrected change
   first. A publisher stops and reports instead, and the corrected text comes in
   a new batch. Update the body and link the comment in Status, keeping earlier
   approvals.
3. Confirm both before proceeding.

If Status lacks the newest valid change, or the body does not match the changes
in effect, add what is missing before other work. First check who made the
change and that approval covers it. Leave out or undo unauthorized changes.
Before retrying, check what was posted.

### New issues

Create the issue, post Change 1 with the approval, research and reasons, then
link it in Status and Decisions. Until Status links it, the issue is incomplete
and its approval unrecorded.

### No comment needed

Checkboxes, Status, and typos or formatting outside criteria and invariants.

## Pull requests

Link the plan and record changes, deviations, story-to-criterion mapping
and verification in the pull request or existing work record using
`.github/pull_request_template.md` when available.

Follow [work record requirements](artifacts.md#documentation-and-work-records).

- Use closing directives only in PRs to the default branch. Elsewhere, use
  issue references.
- When merging into an integration branch, record the completed child issues to
  close later in the PR or work record.
- In the final integration PR to the default branch, carry those issues forward
  with the PR's own completed issues.
- Leave partial, deferred and unrelated work out of the issues to close.

## Auto-merge safeguards

Never enable or initiate auto-merge. Preserve repository merge requirements.

- **Check** that it is disabled when resuming an existing PR and before any
  action that could satisfy merge requirements, including PR updates, branch
  pushes, remote rechecks, status updates and merges. If you cannot confirm it,
  keep work pending.
- **If enabled,** disable it within the approved authority and confirm before
  proceeding.
- **When merging,** avoid commands that can enable auto-merge implicitly,
  including `gh pr merge` on merge-queue branches if checks are pending or
  become pending. If no permitted path avoids auto-merge, keep merge pending.

## Merge and closure

Record the [final approval](approvals.md#final-approval) on the pull request or
in the work record, confirm it and meet the
[auto-merge safeguards](#auto-merge-safeguards). For GitHub pull requests, then
complete these checks before merging.

1. Compare the PR base with the repository's current default branch.
2. List every completed issue the merge should close, including carried-forward
   child issues and the PR's own. Use the completed work and its record, not the
   closing directives in the PR body. The list may be empty.
3. Compare the list in both directions with GitHub's recognized closing issues,
   for example with
   `gh pr view <pr> --json baseRefName,closingIssuesReferences`. Keywords in the
   PR body are not enough.
4. Report unavailable required evidence, missing or unexpected closures, or
   intended closures on a non-default base. Keep merge pending until the problem
   is resolved and the checks pass on recheck.
5. Immediately before merge, confirm the PR head matches the approved revision.
   Use a revision-matching guard when supported, such as
   `gh pr merge --match-head-commit <approved-sha>`. Keep merge pending if the
   match cannot be confirmed.

After merge, confirm each intended issue is closed on GitHub before reporting
completion. Report any open or unverifiable issue and keep completion pending
until resolved.

## Reflection

### When to reflect

Once per ticket, after merge and any applicable deployment verification, the
host automatically takes a brief look for lessons, but not after individual
workers, stages or retries. An explicit "remember this" request triggers the
same review immediately.

### What qualifies

Lessons must be novel, actionable, reusable and supported by evidence, with a
natural existing destination. If none qualifies, say nothing.

- **Look for** user corrections, mistaken assumptions, unnecessary questions or
  retries, workflow friction and approaches worth repeating.
- **Look in** the ticket's available conversation. If context is incomplete, use
  relevant handoffs, review findings and ticket records. Never save transcripts
  for reflection.
- **Check** existing guidance, and skip one-off details and lessons already
  covered or already proposed for the ticket.
- **Keep in this project** project-specific lessons, and any you are unsure
  about. For lessons that apply across projects, propose a separate Workflow Kit
  follow-up and explain why.

### How to propose

Put all lessons in one review. For each, give the reason, destination path and
exact proposed diff, using the narrowest applicable existing instruction,
skill, agent definition or workflow document. Request explicit opt-in for each
one. Without it, make no persistent changes and do not hold up the ticket.

Apply existing change controls to approved suggestions and use follow-up work
for closed tickets. Obtain any designated formal approvals separately.
