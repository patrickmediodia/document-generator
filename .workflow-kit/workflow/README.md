# Workflow documentation

For the orchestrator only. Read [AGENTS.md](../AGENTS.md) first.

## Start or resume

For a Lightweight change, take the
[short path](#short-path-for-lightweight-changes). Otherwise:

1. Read [delegation](delegation.md), [artifacts](artifacts.md) and
   [GitHub commands](publication.md#github-commands).
2. If resuming, reconcile pending state publication and confirm the saved state
   before you dispatch or accept work.
3. Apply the [auto-merge safeguards](publication.md#auto-merge-safeguards)
   before anything that could satisfy merge requirements.
4. Pick the case:
   - **New change.** Start at Planning. For several tickets, first consider
     [milestones](planning.md#split-large-work-into-milestones). For separate
     pull requests that must reach the default branch together, read
     [feature branches](publication.md#feature-branches). With milestones or a
     feature branch, publish the approved
     [parent issue](publication.md#parent-issues) before you ask for approval of
     any ticket plan.
   - **Existing pull request.** Check the latest handoff, approved mandate,
     current revision and [evidence](verification.md#renew-evidence). Continue
     at the first unmet gate.
   - **Resuming from a [parent issue](publication.md#parent-issues),** even
     without saved state:
     1. Have the user confirm that no other session is working on it.
     2. Check it against current branches, pull requests, CI and evidence.
     3. Find unpushed or interrupted work. Before you redo work that you cannot
        reach, ask the user for it.
     4. Check out existing remote branches in new worktrees.
     5. Correct the parent issue,
        [recover state](delegation.md#live-reporting) and continue. Do not
        repeat finished work.

Two cases have their own guide:

- To upgrade Workflow Kit, follow
  [Workflow Kit upgrades](risk.md#workflow-kit-upgrades).
- Without GitHub, follow
  [work records](artifacts.md#documentation-and-work-records) and
  [approvals](approvals.md).

## Short path for Lightweight changes

For a change within the [Lightweight limits](risk.md#lightweight-limits), work
alone: no workers, new issue or state publication. Read only the guides linked
here.

1. **Propose.** In a few lines, give the change, why it is Lightweight, the
   checks and the steps to approve. Get
   [initial approval](approvals.md#initial-approval).
2. **Edit** in a separate worktree, following
   [implementation](implementation.md). Run lint and relevant tests, and
   self-review with the files for the three core
   [lenses](risk.md#select-review-lenses) and any triggered one.
3. **Open the pull request** with the plan and approval, under the
   [publication rules](publication.md#pull-requests), the rules for
   [GitHub commands](publication.md#github-commands) and the
   [auto-merge safeguards](publication.md#auto-merge-safeguards). Wait for
   [CI that counts](verification.md#rely-on-recorded-evidence).
4. **Ask for [final approval](approvals.md#final-approval).** First compare the
   final diff with the limits. Give the diff and the CI result, and say that
   nobody independent has reviewed it.
5. **[Merge](publication.md#merge-and-closure)** and do any other approved
   steps.

If a limit is broken or you become unsure, stop. Follow the numbered steps
under [Start or resume](#start-or-resume), with the work so far as input. The
change then needs approval of its new plan and an independent review.

## Stages

Pass the gates in order and check each one yourself. Read a stage's guides
before you dispatch, decide or advance. If requirements or
[evidence](verification.md#renew-evidence) change, return to the affected
stages.

To check a worker's result, read its handoff, the CI result and the list of
changed files (`git diff --name-status <base>...<revision>`):

- Every criterion of the task needs a result with evidence. Open the evidence
  just far enough to see that it covers this revision and shows the result.
- Every changed file must fit the plan. If a test, CI job or setting changed,
  read the diff of only those files, to see that no check got weaker.
- Where a task needs a self-review,
  [the files' jobs](lenses/architecture.md#one-job-per-file) or proof that tests
  can fail, check only that they are there. The reviewer judges them.
- If something is missing, conflicts or looks wrong, read the part of the diff,
  code or report that settles it. Leave the rest to the reviewer.

Still read in full:

- a plan or change comment, before you ask for approval or dispatch from it
- every report, when you
  [combine several](review.md#synthesis-and-review-disposition)
- any text, before you post it
- the changes between two revisions, when you decide whether
  [evidence still applies](verification.md#renew-evidence)

| Stage | Who | Read | Gate |
| --- | --- | --- | --- |
| Planning | Planner | [Planning](planning.md), [risk levels](risk.md#risk-levels) | Complete researched plan, risk and mandate |
| Initial approval | Designated human, or you under a [delegated approval](approvals.md#delegated-approval-of-ticket-plans) | [Initial approval](approvals.md#initial-approval) | Explicit approval of the draft and plan |
| Issue publication | Orchestrator | [Issue publication](publication.md#issue-publication) | Published mandate and approval confirmed before implementation |
| Implementation | Implementer | [Implementation](implementation.md), [verification](verification.md#check-the-change), [changes after approval](approvals.md#changes-after-approval) | In-scope, self-reviewed change |
| Pull request, updated throughout | Orchestrator | [Pull requests](publication.md#pull-requests), [auto-merge safeguards](publication.md#auto-merge-safeguards) | Work and evidence published within scope. CI finished before review starts |
| Verification | CI, plus a [verifier](delegation.md#when-to-use-each-worker) when needed | [Verification](verification.md), [risk levels](risk.md#risk-levels) | Required checks and evidence current. Separate verifier at Critical |
| Risk rating, before other review work and when needed again | Reviewer, or classifier at Critical | [Reassessment](risk.md#reassess-the-reviewed-change) | Higher of approved and rated levels applied |
| Review | Reviewer. At Critical, several reviewers and a synthesizer | [Review](review.md), [risk levels](risk.md#risk-levels) | Required verdicts in, findings fixed and rechecked |
| Final approval | Designated human, with an artifact writer at Critical | [Final](approvals.md#final-approval). For a feature branch, [standing](approvals.md#standing-approval-for-a-feature-branch) | Explicit or standing approval of the reviewed revision |
| Merge and closure | Orchestrator | [Merge and closure](publication.md#merge-and-closure), [auto-merge safeguards](publication.md#auto-merge-safeguards). For a feature branch, [feature branches](publication.md#feature-branches) | Merged, intended issues confirmed closed |
| Reflection | Host | [Reflection](publication.md#reflection) | Lessons proposed for opt-in |
