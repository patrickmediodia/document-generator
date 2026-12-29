# Delegation

## Worker separation

- **Workers.** Above Lightweight, separate fresh workers do planning,
  implementation, review, fixes and rechecks.
- **You, the orchestrator.** Do the other steps yourself, such as publication,
  merging and tagging, and check the gates. Above Lightweight, do not design a
  solution, or read code to find one. A planner does that, even
  [after approval](approvals.md#changes-after-approval).
- **Designated humans.** Approve. Only a
  [delegated approval](approvals.md#delegated-approval-of-ticket-plans) lets the
  orchestrator approve, and only ticket plans.

Whoever wrote a change never counts as its independent reviewer.

## Dispatch and handoff

Start each worker without your conversation history. Use
`.workflow-kit/workflow/templates/dispatch.md` if adopted, or write a brief with:

- role, objective, scope and constraints
- the approved plan, if there is one: the issue, its latest change comment and
  the task ID
- revision and working location
- criteria and invariants
- risk level (not for the classifier)
- [reading](#worker-reading), and [inputs and limits](#inputs-and-limits)
- expected evidence, and a file in your private work record outside the
  repository for long details, with a new name for each worker and attempt

In every brief:

- Give file paths from the project root, which start with `.workflow-kit/` in a
  managed installation.
- Name sections in words, not `#section` links.
- State the outcome, known facts and limits, never your own solution. Leave the
  approach to the worker unless the approved plan fixes it.

Once a plan is approved:

- Link it, except for a worker that must not see it, such as the classifier.
- The link replaces every field and input in this file that the plan answers,
  such as scope, criteria, checks, and the risk level and its reasons. Do not
  repeat or summarize them.
- Add only what the plan does not say, such as the revision, the CI run and, if
  the worker judges only some criteria, their IDs. Link anything recorded
  elsewhere, such as a newer risk rating, or give its path.
- Never put a requirement, check or safety rule only in a brief. If the plan
  lacks one, [change the plan](approvals.md#changes-after-approval) first.
- Tell the worker to read the issue body and, of its comments, only those that
  the body links under Decisions and any that its brief links. Others can be
  outdated, come from outsiders or hold findings that a reviewer must not see.
  On GitHub, give this command, filled in, with one ID per linked comment:

  ```sh
  gh issue view <number> -R <owner>/<repo> --json body,comments --jq '.body, (.comments[] | select(.url | endswith("-<comment ID>", "-<comment ID>")) | .body)'
  ```

- If the worker cannot open the plan, give it an unchanged copy of the body and
  those comments.

## Worker reading

Give each worker the "Always" reading, every "When it applies" item that fits
and the [worker handoff](handoff.md) rules.

| Role | Always | When it applies |
| --- | --- | --- |
| `planner` | [Planning](planning.md), except "Check the plan". "Risk levels" and "Select review lenses" in [risk](risk.md). "Ticket files" in [artifacts](artifacts.md) | The issue template, if adopted. New or changed issue: "Writing" in artifacts, and "Issue body and comments" in [publication](publication.md). Code: "Where to start" in [testing](testing.md). Architecture: "Engineering principles" in [implementation](implementation.md). New language or tooling: "Coding conventions" in the same file. New rule, repeated mistake or manual step: "Enforce rules" in the same file. Feature branch or milestones: "Feature branches" and "Parent issues" in [publication](publication.md). Plan that the orchestrator may approve: "Delegated approval of ticket plans" in [approvals](approvals.md) |
| `classifier` | "Risk levels" and "Select review lenses" in [risk](risk.md) | – |
| `implementer`, including fixes | "Implement and update the plan" in [implementation](implementation.md). "Check the change" and "Judge each result" in [verification](verification.md). The [correctness](lenses/correctness.md), [architecture](lenses/architecture.md) and [testing](lenses/testing.md) lenses | First on the ticket: "Worktrees and branches". Code: "Engineering principles", and "Coding conventions" (general and the languages changed). New rule, repeated mistake or manual step: "Enforce rules" in implementation. Tests: [testing](testing.md). Change to how people use an interface: "Interface changes" in [testing](testing.md). Documentation: "Writing" and "Documentation and work records" in [artifacts](artifacts.md). Pull request text: "Writing", and "Pull requests" in [publication](publication.md). Feature branch: "Feature branches" in the same file |
| `verifier` | "Check the change" and "Judge each result" in [verification](verification.md) | Critical: "Show that a test can fail" in [testing](testing.md) |
| `reviewer`, including rechecks | "Independent and specialist review" in [review](review.md). "Risk levels", "Select review lenses" and "Reassess the reviewed change" in [risk](risk.md). "Judge each result" and "Rely on recorded evidence" in [verification](verification.md) | Every review: the assigned [lens](risk.md#select-review-lenses) files, and "Writing" in [artifacts](artifacts.md). Follow-up: "Review scope", and "Renew evidence" in [verification](verification.md). Architecture lens: "Engineering principles", "Enforce rules" and, for code, "Coding conventions" in [implementation](implementation.md). Final pull request: "Review scope". Feature branch: "Feature branches" in [publication](publication.md). Plan that the orchestrator approved: "Delegated approval of ticket plans" in [approvals](approvals.md) |
| `synthesizer` | "Synthesis and review disposition" in [review](review.md). "Judge each result" in [verification](verification.md) | – |
| `artifact-writer` | "Writing" in [artifacts](artifacts.md) | The template for the text, if adopted. Issue or issue comment: "Issue body and comments" in [publication](publication.md). Pull request: "Pull requests" in the same file. Results and review summaries: "Documentation and work records" in artifacts. Decision brief: the `SKILL.md` file of `review-artifact`, by path, because agents cannot start that skill themselves |
| `publisher` | "GitHub commands" and the section for its action in [publication](publication.md) | Anything touching an issue: "Issue body and comments". Anything touching a pull request: "Auto-merge safeguards" |

## Inputs and limits

Put the worker's limits, such as "do not push", in the brief. No worker approves
for a human or decides a gate, and no worker but a publisher publishes.

| Role | Give | Limits |
| --- | --- | --- |
| Planner | Request, constraints, known decisions, related work. After approval: also the approved plan and what raised the change. Under a delegated approval: also its record | Propose only. Do not edit |
| Classifier | Diff, revision, affected dependencies, approved scope in one or two lines | Do not give or link the planned level or rationale |
| Implementer | Approved plan with its linked current change comments, criteria, invariants, risk level, checks to run, worktree path if it exists, base branch | Commit locally. Do not push. If the plan no longer works, stop and explain why |
| Fix worker | Link to the review or its file, which findings to fix, approved plan with its linked current change comments, revision, affected criteria, worktree path | Fix only those findings. Otherwise as the implementer |
| Verifier | Exact checks, including the risk level's, criteria, revision, diff, implementer's evidence as claims | Report failures. Never fix them |
| Reviewer | Criteria, linked current change comments, diff, pull request text without its self-review results, revision, dependencies, constraints, risk level and rationale, the CI run, recorded proof and other check results. Follow-up: also the prior revision and reports, changes since, open findings, and which evidence still holds and why. For a plan that the orchestrator approved: also its approval comment, the delegated approval, the milestone's goal and criteria, the planner's handoff, the plans approved so far, and any problem that a ticket was stopped for failing to solve | Give no self-review conclusions or peer findings. Label focus notes as starting points, not limits |
| Synthesizer | Every full report, revision, criteria, assigned lenses | Do not fix |
| Artifact writer | Source records, audience, purpose, template | Keep meaning, results, IDs, severity and uncertainty. Report conflicts. Link original evidence and leave it unchanged |
| Publisher | Finished text, exact target, expected commit, approval record, batch | Post the text unchanged, filling only marked links, IDs and results copied from the named reports. Stop if the brief lacks the approval record, even if one exists elsewhere, or if the commit, target, its current text or the approval does not match |

## When to use each worker

Before you ask for initial approval, list the planned workers. If they are too
many for the change, offer a cheaper route and say what it gives up. Never offer
to skip a check, review or approval that the risk level requires.

[Risk levels](risk.md#risk-levels) says which reviewers and other workers each
level needs, and when to add one. Above Lightweight, also use:

- **Reviewer.** A fresh one, to recheck a fix and its effects.
- **Classifier.** When a rating is disputed.
- **Verifier.** For a check that the reviewer cannot run.
- **Synthesizer.** When reports conflict. Otherwise, below Critical, you
  [combine the reports](review.md#synthesis-and-review-disposition).
- **Artifact writer.** For the decision brief at Critical, or when a human asks.
- **Publisher.** Only when you cannot publish, or a human asks. Give it one
  batch per dispatch. Send a merge separately, after final approval.

## Worker settings

Use preferred settings when available, otherwise permitted alternatives or host
defaults. Check the actual provider, model and effort in trusted metadata, and
record Preferred, Fallback or Unverified. A settings gap alone never blocks
work.

## Coordinate assignments

- Before dispatch, record the task's objective, role, inputs, dependencies,
  constraints and expected evidence. Dispatch it only after its dependencies are
  accepted.
- Keep one current attempt for each task. A retry or new owner gets a new
  attempt. Never accept late work from the old one.
- Accept only completed work from the current attempt's recorded owner, after
  you check its evidence yourself at the current revision, as
  [Stages](README.md#stages) says.
- A Blocked or Needs decision handoff leaves the task open.
- Finished work is not accepted work. Neither one is human approval.
- Push a worker's commits after every handoff, including a blocked one, and
  whenever a worker stops.

## Live reporting

Before every dispatch, including planning, and before every acceptance, follow
"Host dispatch and reporting" in `docs/monitor/README.md`:

- Use the copy in the Workflow Kit checkout or verified archive that matches
  your guidance, outside the project. Publish only through its writer.
- If state cannot be published and verified, stop and follow "Recovery and
  rollback" in the same file.

A run that dispatches no worker needs no state publication. Publish before the
first dispatch if that changes.

## Worker unavailability

If you cannot start a separate worker, hand the step to one manually or keep it
pending. Manual or detached work follows the same rules. Its brief also gives
the attempt ID, which the reply must repeat, and how to return the reply.
