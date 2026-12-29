# Planning

## Research

Before you propose a plan, research official guidance from maintainers or
standards bodies, for the versions in use. Scale it to complexity, risk and
uncertainty. One source may be enough for a routine change.

In your handoff and the draft [Change 1](publication.md#new-issues):

- Link the guidance, with versions, and say how it applies.
- If research is blocked or finds nothing, record what you tried and the gaps,
  and mark unsupported assumptions as unverified.

Design for the requirements, constraints and future needs that are approved or
measured, not guessed:

- For material decisions, compare viable alternatives on risk, failure handling,
  reversibility and maintenance cost. Explain the trade-offs and compatibility
  constraints.
- Prefer the simpler option unless a concrete need justifies more.
- Check project code, the standard library and existing dependencies before new
  code or a new dependency. Give the reason for a new dependency, weighing its
  maintenance, license and security.

## Draft the plan

Draft the issue and [Change 1](publication.md#new-issues). For the issue, use
`.github/ISSUE_TEMPLATE/task.md` if available. Include:

- Scope, user stories (US), testable criteria (AC) with failure cases, and
  invariants (INV), with stable IDs
- For each new rule, [what enforces it](implementation.md#enforce-rules), or why
  it stays an instruction
- Steps, the ticket's limits, safety rules, checks, reviews and human decisions,
  because a brief only links to them
- Tasks, each with its objective, role, dependencies and expected evidence. Set
  outcomes, not steps
- The [risk level](risk.md#risk-levels), why, and why the next level up does not
  apply
- The [review lenses and assignments](risk.md#select-review-lenses). At
  Critical, who assesses migration and rollback

For a change after approval, draft the next
[change comment](publication.md#change-the-body) and the edits to the body
instead.

## Split large work into milestones

Use milestones when the work needs several tickets and part of it would be
useful alone. Each milestone leaves something usable, even if the rest is never
built: "Users can export one report", not "Backend done".

1. List them in the [parent issue](publication.md#parent-issues), most valuable
   or uncertain first.
2. Plan tickets for the current milestone only. Give each later one a one-line
   goal.
3. When its work is merged and its tickets closed, show the designated human
   what now works. Ask whether to continue, change the later milestones or stop.
   Do not plan or start the next one until they choose. Choosing to continue,
   even in advance, does not approve the next milestone's ticket plans or
   merges.

The human may also agree in advance to continue. Record on the parent issue
which milestones this covers and how many may wait for their merge at once. For
those, do not ask whether to continue, and you may
[build on a waiting milestone](publication.md#build-on-a-waiting-milestone).

If they stop:

- Partway through a milestone, first ask whether to finish, merge or drop the
  work under way. Merge only if what is done works without the rest, and close
  the pull requests that will not be merged before any final merge.
- For each ticket that has not reached the default branch, and each remaining
  milestone, ask whether to drop or defer it, and record that. Unlink those
  tickets, leave deferred ones open and close dropped ones as not planned.
- Close the [parent issue](publication.md#parent-issues).

## Check the plan

Before asking for approval, or giving it under a
[delegated approval](approvals.md#delegated-approval-of-ticket-plans), the
orchestrator checks the research and decisions, and returns an incomplete plan
to the planner. Keep the work pending while required evidence or decisions are
open.

Then read the visible part of the issue as the approver. Can they understand and
approve the change from it alone, and does everything there help them? Fix the
text before you ask or approve, without dropping a
[decision, cost, risk or irreversible step](publication.md#what-goes-where).
