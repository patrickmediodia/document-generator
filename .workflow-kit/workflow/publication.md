# Publication

## GitHub commands

Name the project's repository in every `gh` command for it, with `-R` or in the
`gh api` path, not as `{owner}/{repo}`. Name a host other than github.com too,
in `-R` or with `--hostname`. Otherwise, `gh` may act on another repository,
such as Workflow Kit's.

## Issue publication

After [initial approval](approvals.md#initial-approval), publish or update the
issue as [below](#issue-body-and-comments) before implementation.

## Issue body and comments

The body states what is true now. Comments log how it got there. The body and
the comments that it links under Decisions always give the whole current plan.
Without GitHub, split the work record the same way. Older tickets can keep their
current layout, but before you dispatch from one, link its current change
comments under Decisions.

- Never put credentials in any record, posted or not. In anything public, never
  post local paths or private host or session data. If any of this happens,
  revoke the credentials and remove every copy, including edit history.
- Never fold away, or leave only in a comment, a decision, cost, risk or
  irreversible step that the approver is approving. State it in the visible body
  and link the detail.
- Before you retry a post, check what was already posted, even if your brief
  limits which comments you read.

### What goes where

- **Visible body.** A summary (what the change gives and depends on, risk level,
  main risk, cost, irreversible steps and the approver's decisions), status
  (stage, approvals, pull request, latest change), requirements and scope. Each
  current decision is one sentence, linked to its comment.
- **Folded in `<details>`.** Detailed risk and review, tasks, planned checks,
  migration and rollback. Never nest folds, and leave a blank line after
  `</summary>` and before `</details>`.
- **Comments.** Detailed design, exact wording, research and reasons, linked
  from the body. Also verification results, review summaries and approvals.
  Correct a comment with a new one that links back.

### Change the body

Tick a criterion or invariant only with current passing evidence, and link that
evidence from the work record.

Checkboxes, Status, "Where to resume", and typo or formatting fixes outside
criteria and invariants need no comment. For any other change, get any required
[approval](approvals.md), then:

1. Post a comment titled "Change N: what changed", with the before, after,
   reason, approval and anything superseded, quoting criteria and invariants
   exactly. For each decision whose design or exact wording changed, add its
   full current design and wording, not only the difference. Fold long detail
   and any fully replaced plan.
2. Reread the live body. If the "before" text changed, post a corrected change
   first. A publisher worker stops and reports instead.
3. Update the body, keeping earlier approvals. Link the comment in Status and
   from each decision whose design it gives, in place of the older link.
4. Confirm the comment and the body.

If Status or the body does not match the approved change comments, repair that
before other work:

1. Check who made the change and that approval covers it.
2. Leave out or undo what nobody approved.
3. Add what is missing.

### New issues

1. Create the issue.
2. Post Change 1, a change comment, exactly as the approver saw it.
3. Post the approval as a separate comment.
4. Link both in Status, and Change 1 in Decisions.

## Pull requests

- Use `.github/pull_request_template.md` if available, or without GitHub the
  work record. Link the plan, record changes, deviations, which criteria meet
  each story, and verification, and follow the
  [work record requirements](artifacts.md#documentation-and-work-records).
- Keep visible the linked issues, each criterion's result, open findings and
  decisions, and a summary: what changed, final risk, main risk, irreversible
  steps, deviations and what the approver decides. Fold the rest
  [as in an issue](#issue-body-and-comments).
- Use closing keywords only in pull requests to the default branch. Elsewhere,
  use `Refs`, and keep closing keywords out of commit and merge messages.
- Never close partial, deferred or unrelated work. An issue is partial while one
  of its criteria still needs a later pull request or a check after deployment.
  Use `Refs` for it and keep it open. The orchestrator gets a check after
  deployment run, records the result and, if it passes, closes the issue.

## Feature branches

Use a feature branch when two or more tickets, each with its own pull request,
must reach the default branch together. Project rules may name another target
branch, but cannot waive [final approval](approvals.md#final-approval) for the
default branch. With [milestones](planning.md#split-large-work-into-milestones),
give each milestone that needs a feature branch its own branch. Merge that
branch into the default branch before you start the next milestone.

### Ticket merges

- After the parent issue's [initial approval](approvals.md#initial-approval),
  the orchestrator creates `feature/<parent-id>-<slug>` from the latest remote
  default branch. Create a milestone's branch when it starts, and name it for
  the milestone.
- Start each ticket worktree from the latest remote feature branch, and target
  its pull request there. Use `Refs`, with no closing keywords in commit or
  merge messages.
- Before each merge, confirm the checks on the current head, even on a protected
  branch.
- When a ticket's last pull request has merged and nothing else is left to do,
  keep its issue open and label it `in-feature-branch`, creating the label if
  you can. Remove the label if the work is reverted or dropped.

To move a ticket pull request from `main` to the feature branch, change its
base and replace `Closes` with `Refs`. Note any closing keywords in its commits
for the [final merge](#final-pull-request), compare the diff with the approved
change and get new CI. Changing the base may not start CI; reopening the pull
request does.

### Update from `main`

Never rewrite the feature branch or pushed history. Merge `main` into a new
branch from the feature branch, and merge that branch back through a pull
request, with a merge commit. A clean update needs CI. One with conflict
resolutions also needs review.

### Final pull request

After the first ticket merges, open a draft pull request from the feature branch
to the default branch, so that CI tests the combined code. It lists `Closes` for
each completed ticket and `Refs` for the parent issue, and needs
[review](review.md#review-scope).

Before it merges:

- Deleting the feature branch retargets open ticket pull requests. So first
  merge, retarget or close each of them, as the designated human chooses.
  Restore `Closes` on any retargeted to the default branch.
- The orchestrator tells the approver which issues the closing keywords in the
  final pull request's commits would close.

After it merges, reopen any issue that should have stayed open,
[confirm the closures](#merge-and-closure) and remove the label from closed
issues.

## Parent issues

A feature branch or a set of milestones needs a parent issue. A single ticket
does not. Link each ticket to it as a sub-issue. Without sub-issues, list the
tickets in it.

Its body holds what a new session needs to resume, linking to ticket plans,
approval status, evidence and reviews instead of copying them:

- the goal and current decisions
- the approvals and what they cover
- the order of work, with dependencies and unplanned steps
- what each [milestone](planning.md#split-large-work-into-milestones) makes
  possible, and its status
- each feature branch and its final pull request
- "Where to resume": each active ticket's stage, branch, last pushed revision,
  next step and what is waiting on people

Keep it current:

- Update it when a stage changes, a worker is dispatched or hands off, or a
  decision is requested or made. You may batch updates.
- Before you ask for approval of a ticket plan, post the finished plan as a
  comment marked "Not approved".
- The orchestrator closes it once every included ticket is confirmed closed and
  any final pull request that will merge has merged.
- With milestones, the orchestrator also waits until the last milestone's work
  is merged or the designated human stops.
- A deferred or dropped ticket is no longer included once it is unlinked or
  recorded there as deferred or dropped.

## Auto-merge safeguards

Never enable or initiate auto-merge. Preserve repository merge requirements.

- Confirm that auto-merge is disabled when you resume a pull request, and before
  anything that could satisfy merge requirements, such as pull request updates,
  branch pushes, remote rechecks, status updates and merges. If you cannot, keep
  the work pending.
- If it is enabled, disable it within the approved authority and confirm first.
- Do not merge with a command that can enable it implicitly, such as
  `gh pr merge` on a merge-queue branch while checks are or may become pending.
  With no other permitted way, keep the merge pending.

## Merge and closure

If a step fails or you cannot confirm it, hold the merge and report why.

1. Record and confirm the [final approval](approvals.md#final-approval).
2. Meet the [auto-merge safeguards](#auto-merge-safeguards).
3. On GitHub, confirm the base (the default branch or, for a ticket on a feature
   branch, that branch) and that GitHub will close exactly the right issues:
   `gh pr view <pr> --json baseRefName,closingIssuesReferences`. The right
   issues are every issue that this merge completes, including carried-forward
   tickets, or none for a merge into a feature branch. Take them from the work
   record, not the pull request body.
4. If the base has moved since the checks and reviews, first decide whether they
   still apply under [renew evidence](verification.md#renew-evidence). Right
   before you merge, confirm that the head is the approved revision, or a later
   one that an [early approval](approvals.md#final-approval) covers. Guard the
   merge where you can: `gh pr merge <pr> --match-head-commit <sha>`.
5. Confirm that each issue the merge should close is closed. Report any that
   you cannot confirm, and keep completion pending. For a ticket under a
   [parent issue](#parent-issues), also follow that section. If the parent has
   milestones, also follow
   [Split large work into milestones](planning.md#split-large-work-into-milestones).

A pull request moved from `main` to a feature branch may still list its old
closing link. That alone does not hold the merge, but confirm afterwards that
the issue is still open.

## Reflection

Once per ticket, after merge and any deployment check, or at once when the user
says "remember this":

1. From corrections, friction and approaches worth repeating, keep only new,
   reusable lessons that evidence supports and that have a natural home. Skip
   what was already proposed. A repeated mistake counts even if already covered
   or proposed. If none qualifies, say nothing.
2. Propose them together, each with its reason, destination and exact diff. For
   a repeated mistake, propose a [check](implementation.md#enforce-rules) before
   an instruction.
3. Change nothing without an explicit yes for each lesson. That yes is not a
   formal approval. Do not hold up the ticket for it.
4. Apply approved lessons under the usual change controls, as follow-up work if
   the ticket is closed.

Never save transcripts for reflection. Keep project-specific or uncertain
lessons in this project. Propose cross-project ones as a separate Workflow Kit
follow-up.
