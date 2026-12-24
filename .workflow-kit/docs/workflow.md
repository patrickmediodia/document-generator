# Workflow documentation

This index is for the orchestrator. Workers follow their brief and role, and do
not need this file. Read [AGENTS.md](../AGENTS.md) for project instructions,
then use this index to find the reading and gates for the current stage.

## Start or resume

Before dispatching any worker, including the first planner or a manual
assignment, follow the mandatory
[workflow state publication procedure](workflow/delegation.md#live-reporting).
When resuming, reconcile pending publication and confirm current saved state
before dispatching or accepting work. Direct answers to questions without a
requested change require no orchestrated run.

- **New change.** Start at Planning in the [stages](#stages) table.
- **Existing pull request.** First follow the
  [auto-merge safeguards](workflow/publication.md#auto-merge-safeguards).
  Check the latest handoff, approved mandate, current revision and
  [evidence](workflow/verification.md#renew-evidence), then resume at the
  first unmet gate.

## Roles

Before acting, the orchestrator reads [delegation](workflow/delegation.md) and
[artifacts and work records](workflow/artifacts.md), then the guidance for the
current stage.

- **Orchestrator.** Read the guidance for the current stage before dispatching,
  checking gates, recording decisions or advancing to the next stage. Follow
  the [exception routes](#exceptions) where applicable.
- **Workers.** Read what the
  [worker reading table](workflow/delegation.md#worker-reading) lists for the
  role, as named in the brief. Return the [handoff](workflow/handoff.md).
- **Designated humans.** Make the decisions governed by
  [approvals](workflow/approvals.md). The orchestrator confirms recorded
  approval at the corresponding gate.
- **Host.** Follow the [reflection procedure](workflow/publication.md#reflection)
  once per ticket after merge and any applicable deployment verification, or
  immediately on an explicit “remember this” request.

## Stages

Follow the gates in order, returning to affected stages when requirements or
evidence change. After initial approval, use the
[changes after approval](workflow/approvals.md#changes-after-approval) rules
to dispatch authorized work, including PR creation and updates as needed
throughout the change. Apply the
[auto-merge safeguards](workflow/publication.md#auto-merge-safeguards) before
any action that could satisfy merge requirements.

| Stage | Participant | Orchestrator reads | Decision or gate |
| --- | --- | --- | --- |
| Planning | Planner, orchestrator | [Planning](workflow/planning.md), [risk levels](workflow/risk.md#risk-levels) | Complete researched plan, risk and proposed mandate |
| Initial approval | Orchestrator, designated human | [Initial approval](workflow/approvals.md#initial-approval) | Explicit approval of the draft and plan |
| Issue publication | Publication worker, orchestrator | [Initial approval](workflow/approvals.md#initial-approval), [issue publication](workflow/publication.md#issue-publication) | Confirm the published approved mandate before implementation |
| Implementation | Implementer or fix worker | [Implementation](workflow/implementation.md), [verification](workflow/verification.md#check-the-change) | In-scope change and self-review against current evidence |
| Risk rating (before review, and again when needed) | Classifier, orchestrator | [Reassess the reviewed change](workflow/risk.md#reassess-the-reviewed-change), [verification](workflow/verification.md#renew-evidence) | Apply the higher of the approved and classified levels, and meet agreed and newly applicable requirements for the reviewed revision |
| PR creation and updates (throughout authorized work) | Publication worker, orchestrator | [Pull requests](workflow/publication.md#pull-requests), [auto-merge safeguards](workflow/publication.md#auto-merge-safeguards), [changes after approval](workflow/approvals.md#changes-after-approval) | Publish or update the work and its evidence within the approved scope |
| Verification | [Verification or recheck worker](workflow/delegation.md#when-to-use-each-worker), when needed | [Verification](workflow/verification.md), [risk levels](workflow/risk.md#risk-levels) | Required current checks and evidence. A separate verifier is required at Elevated and Critical |
| Review | Independent or specialist reviewer, synthesis worker | [Review](workflow/review.md), [risk levels](workflow/risk.md#risk-levels), [verification](workflow/verification.md#renew-evidence) | Required verdicts and dispositions, then fixes and rechecks where needed |
| Final approval | Artifact writer (Elevated and Critical), orchestrator, designated human | [Final approval](workflow/approvals.md#final-approval) | Confirm explicit final approval for the reviewed revision |
| Merge and closure | Publication worker, orchestrator | [Final approval](workflow/approvals.md#final-approval), [auto-merge safeguards](workflow/publication.md#auto-merge-safeguards), [merge and closure](workflow/publication.md#merge-and-closure) | Merge through the established process and confirm intended issue closure |
| Reflection | Host | [Reflection](workflow/publication.md#reflection) | Evaluate reusable lessons at the designated time under the opt-in rules |

## Exceptions

| Situation | Follow |
| --- | --- |
| Required writer unavailable or state publication unconfirmed | [Workflow state publication](workflow/delegation.md#live-reporting) |
| Worker unavailable | [Worker unavailability](workflow/delegation.md#worker-unavailability) |
| Worker settings preference unavailable or unverified | [Worker settings](workflow/delegation.md#worker-settings) |
| Minor in-scope plan edit | [Changes after approval](workflow/approvals.md#changes-after-approval) |
| Classified risk differs from the approved level | [Reassess the reviewed change](workflow/risk.md#reassess-the-reviewed-change) |
| Material scope change | [Planning](workflow/planning.md), [risk](workflow/risk.md), [changes after approval](workflow/approvals.md#changes-after-approval) |
| Missing required approval or unconfirmed publication | [Changes after approval](workflow/approvals.md#changes-after-approval) |
| Stale or missing evidence, or changed reviewed revision | [Renew evidence](workflow/verification.md#renew-evidence) and follow the affected review, risk and approval gates |
| Local-only repository or no Git | [Worktrees and branches](workflow/implementation.md#worktrees-and-branches) |
| No GitHub | [Work records](workflow/artifacts.md#documentation-and-work-records) and [approvals](workflow/approvals.md) |
| Merge requirements, base, closing issues or head cannot be confirmed | [Auto-merge safeguards](workflow/publication.md#auto-merge-safeguards) and [merge and closure](workflow/publication.md#merge-and-closure) |

## Ticket files

Follow [ticket files](workflow/artifacts.md#ticket-files) for the rules on
artifact definitions, stable IDs and references within and across tickets.
