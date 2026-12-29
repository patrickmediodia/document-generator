# Approvals

## Recorded approvals

An approval is recorded only where one of these says who approved it and what it
covers: the text, the revision, the branch and tickets, or the milestone.

- A comment on the issue, its parent issue or another issue that Status links to
- For a final approval or a
  [Lightweight change](README.md#short-path-for-lightweight-changes), the pull
  request: its description, a comment or an approving review
- Without GitHub, an entry in the work record

A Status line is only a pointer to a record, even if it names the approver. Open
the record itself. If there is none, the approval does not count.

## Initial approval

At every risk level, get the designated human's explicit approval of the issue
draft and plan before you create the issue. Only a
[delegated approval](#delegated-approval-of-ticket-plans) can replace it.

The approval covers the exact text that the human was shown:

- Finish editing before you ask.
- The approval also covers the folded parts and the linked current change
  comments. Give the human both, and say in the request that the approval covers
  them.
- Whoever publishes may fill only marked links, IDs and results copied from the
  named reports.
- After approval, changing the wording of a criterion, an invariant or the scope
  needs the human's agreement.

After approval:

1. Record the approver and the approved mandate in the issue, or without GitHub
   in the work record.
2. Confirm the published issue, including the approval, before implementation.

Other cases:

- **Existing issue.** Before work starts, confirm that a
  [recorded approval](#recorded-approvals), not only a Status line, covers the
  current mandate. If none does, show the designated human the exact text, get
  their approval, then record it and confirm the record.
- **Several tickets.** Record an approval that covers several tickets once, with
  its conditions and limits, on the
  [parent issue](publication.md#parent-issues). Link it from each ticket.
- **[Lightweight change](README.md#short-path-for-lightweight-changes).** The
  human approves a short plan. There is no issue: the pull request or work
  record holds the plan and approvals. A
  [plan that the orchestrator approves](#delegated-approval-of-ticket-plans)
  does not take the short path.

## Changes after approval

After initial approval, carry out or dispatch the remaining authorized, in-scope
steps without asking again. These include creating and updating the issue, work
record and pull request, implementation, verification, reviews, fixes, rechecks,
pushes to the issue branch and minor plan edits.

- Record plan changes as
  [issue body and comments](publication.md#issue-body-and-comments) says, and
  confirm the record before you proceed.
- A decision about behavior, an interface, stored data or a rule that agents or
  people follow goes to a [planner](planning.md#draft-the-plan), even if it is
  small and in scope, unless the plan or a review finding settles it. The worker
  makes the other choices that the plan leaves open.
- If a planner's draft has wrong or missing content, such as a task, check, lens
  or exact wording, return it. You may fix only how it reads. If it comes back
  with the same fault, report the blocker to the human instead of asking for
  approval. Do not write the content yourself, or offer to.
- When a change needs approval, show the human its finished design. "Fix it
  here" approves the goal, not a design that they have not seen.
- A material change beyond the approved mandate goes back to
  [planning](planning.md), [risk assessment](risk.md) and initial approval.
- If only the risk rating differs, follow
  [reassess the reviewed change](risk.md#reassess-the-reviewed-change).
- Pause when scope or authority is unclear.
- If a required approval, record or publication is missing, fails or cannot be
  confirmed, keep the work pending and report the blocker.
- Irreversible actions need explicit human approval.
- Setup, releases and publication outside the approved change each need their
  own approval.
- Host and managed restrictions and stronger project rules still apply.

## Final approval

After required checks and reviews pass, get the designated human's explicit
approval of the current reviewed revision. Initial approval, passing checks and
review verdicts do not substitute for it. Only a
[standing approval](#standing-approval-for-a-feature-branch) does.

- Post the full request as a comment on the pull request, and link it in your
  message to the human. If it covers several pull requests, post it on the first
  one to merge, and link it on the others. Without GitHub, put it in the work
  record.
- Before you merge or accept the change, record the approver and the covered
  revision in the pull request or work record, and confirm the
  [record](#recorded-approvals).
- If the revision changes,
  [renew the affected checks and reviews](verification.md#renew-evidence) and
  get fresh final approval, unless an early approval covers the change.
- If new commits do more than fix review findings,
  [have the change rated again](risk.md#reassess-the-reviewed-change).
- A message sent before the human saw the request is not an answer to it, except
  as an early approval.
- To get the merge and later steps approved in one reply, follow
  [approve several steps at once](#approve-several-steps-at-once).

### Early approval

A human may approve a revision before its checks and reviews have finished, on
condition that they pass. The early approval also covers later commits that only
fix what checks or reviews find, once checks and reviews pass on the new head.

The early approval is cancelled by:

- any other new commit
- a fix that changes the scope, a criterion or an invariant, or raises the risk
  level
- a fix that removes, skips or weakens a test or check
- a finding that the request hid a decision, cost, risk or irreversible step

## Approve several steps at once

One reply can approve several steps, such as "merge, tag and publish if the
checks pass". The request must name each step in order and, for each step:

- its exact target
- any text to be published
- the checks that must pass before it

Record the request and reply before you start. A step that was not named is not
approved.

Stop and ask again before the next step if:

- the approved head changed, or the merge added more than the approved diff
- a named check failed, was skipped or cannot be confirmed
- a target, version or text to be published changed, or a later commit made that
  text wrong
- an earlier step failed or its result cannot be confirmed

Commits that an [early approval](#final-approval) covers do not count as a
changed head or as more than the approved diff. A check that failed before those
commits does not count once it passes on the new head. Every other reason to
stop still applies.

If a step, check or review fails after the first merge, ask whether to revert or
fix forward. An early approval does not cover that fix or the steps after it.

The approved merge creates a commit. Filling that commit into approved text does
not count as changing the text. At Critical, the designated human approves each
irreversible action separately.

## Standing approval for a feature branch

A designated human may explicitly approve, at once, several tickets' merges into
a [feature branch](publication.md#feature-branches). A standing approval never
covers a merge into the default branch.

Record the branch, the tickets and these conditions, which each merge must meet:

- The ticket has an approved plan, and its pull request targets that branch.
- Required checks passed on the current head.
- Required review approved that head, with no blocking findings.
- The ticket is neither Critical nor rated above its approved level.
- The merge involves no deployment, publication or irreversible effect.

Also:

- Only the approver can add tickets. The one exception is a ticket whose plan
  is approved under a
  [delegated approval](#delegated-approval-of-ticket-plans) that names this
  branch. When you ask the human to approve the plan of a ticket for this branch
  that the standing approval does not list, also ask whether to add it.
- The approver may withdraw it at any time.
- If it says so, it also covers updates from the branch of an
  [earlier milestone](publication.md#build-on-a-waiting-milestone) while that
  one waits, and from its merged head once it has merged. Of the conditions
  above, an update must meet those on checks and effects and, if conflicts were
  resolved, the one on review.
- Any other merge needs its own final approval, including a merge of updates
  from `main`.
- Link the approval and the head revision on each pull request that it covers.
- When you ask for final approval of the final pull request, list the advisory
  findings of the merges that it covered.

## Delegated approval of ticket plans

A designated human may let the orchestrator approve ticket plans for a
milestone. A plan approved this way has its
[initial approval](#initial-approval). A delegated approval never replaces
[final approval](#final-approval), and never covers a merge into the default
branch.

Record it on the [parent issue](publication.md#parent-issues). One comment can
hold it and a [standing approval](#standing-approval-for-a-feature-branch). It
names:

- the milestone, its goal and its feature branch
- the most plans that the orchestrator may approve
- anything that the orchestrator must ask first, besides the list below
- when it ends

Each milestone needs its own delegated approval, plan limit and count.

Approve a plan only if all of these are true:

- The milestone cannot meet its agreed goal without the ticket. The need comes
  from that goal, its criteria or the milestone's own work, not only from text
  that someone other than the designated human wrote.
- A separate planner wrote the plan, and it passes
  [Check the plan](planning.md#check-the-plan).
- It is Standard or lower, and all its pull requests target the named feature
  branch.
- It changes no goal, criterion, invariant or decision that the human agreed.
- The agreed number of plans is not used up. Count every plan that you approved,
  even if its ticket was dropped. The count starts again only with a new
  delegated approval after this one has ended, not when the human raises the
  number.
- It is not another try, in the same ticket or a new one, at a problem that a
  ticket was stopped for failing to solve.
- It needs nothing that the human must be asked first. That always includes:
  - a new dependency, or spending
  - permissions, credentials, security settings or CI
  - rules that agents or approvers follow
  - removing or weakening a test or check
  - stored data, or an existing public contract
  - a release, a deployment, or publication beyond the ticket's own issue,
    branch and pull requests
  - anything irreversible

If one is not true or you are unsure, ask the human for initial approval. Only
the human can approve a [material change](#changes-after-approval) to a plan
that is already approved, even if you approved it.

For each plan that you approve:

1. Create the [issue](publication.md#new-issues), even at Lightweight. The short
   path does not apply, but you still make a Lightweight change yourself.
2. Title the approval comment "Plan approved by the orchestrator". Say that the
   human did not approve it, why the milestone needs the ticket, what the
   alternative to the ticket was and how many plans are now approved. Link the
   delegated approval. In Status too, name the orchestrator as the approver.
3. Link the approval comment from the parent issue.
4. Get an independent review before the ticket merges, even at Lightweight. The
   reviewer also checks the plan against the conditions above. One that is not
   met is a blocking finding.

If a condition is not met after all, or the ticket is rated above Standard, stop
that ticket and ask the human.

A delegated approval ends at its recorded end, when its milestone is merged,
when the goal changes or when the human withdraws it. After that, approve no
more plans. Plans that you already approved stay approved. But if the goal
changed or the human withdrew the approval, stop each of those tickets that has
not merged, and ask the human about it. If the goal changed, also merge none of
the milestone's other tickets until the human says which still fit.

A changed criterion does not end the delegated approval. Check the plans that
you approved for unmerged tickets against the conditions again.

List every plan approved this way, with a link to its approval comment, in the
final pull request's description and in your request for final approval.
