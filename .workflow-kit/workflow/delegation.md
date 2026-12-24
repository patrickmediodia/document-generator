# Delegation

## Worker separation

Divide the work as follows:

- **Workers.** Above Lightweight, give planning, implementation, review, fixes
  and rechecks to separate fresh workers, and add others only when
  [the change needs them](#when-to-use-each-worker).
- **Orchestrator.** Does the remaining steps itself, including publication,
  merging and tagging, and checks gates.
- **Designated humans.** Approve.

Whoever wrote a change never counts as its independent reviewer.

## Dispatch and handoff

Start each worker without your conversation history. Use
`.workflow-kit/workflow/templates/dispatch.md` if adopted, or write a brief with:

- Role, objective, scope and constraints
- Revision and working location
- Criteria and invariants
- Risk level (not for the classifier)
- Required reading, inputs and limits from the tables below
- Expected evidence

In every brief:

- Give file paths from the project root, which start with `.workflow-kit/` in a
  managed installation.
- Name sections in words, because file tools ignore `#section` links.
- Tell the worker to open `AGENTS.md` only if its host does not load it.
- State the outcome and limits. Leave the approach to the worker unless the
  approved plan fixes it.

## Worker reading

This table is the authority for worker reading. Every worker also reads the
[worker handoff](handoff.md) rules. Check each brief against the table and add
every "When it applies" item that fits.

| Role | Always | When it applies |
| --- | --- | --- |
| `planner` | [Planning](planning.md), except "Check the plan". "Risk levels" and "Select review lenses" in [risk](risk.md). "Ticket files" in [artifacts](artifacts.md) | The issue template, if adopted. New or changed issue: "Writing" in artifacts, and "Issue body and comments" in [publication](publication.md). Code: "Where to start" in [testing](testing.md). Architecture: "Engineering principles" in [implementation](implementation.md). New language or tooling: "Coding conventions" in the same file |
| `classifier` | "Risk levels" and "Select review lenses" in [risk](risk.md) | – |
| `implementer`, including fixes | "Implement and update the plan" in [implementation](implementation.md). "Check the change" in [verification](verification.md). The [correctness](lenses/correctness.md), [architecture](lenses/architecture.md) and [testing](lenses/testing.md) lenses | First on the ticket: "Worktrees and branches". Code: "Engineering principles", and "Coding conventions" (general and the languages changed). Tests: [testing](testing.md). Documentation: "Writing" and "Documentation and work records" in [artifacts](artifacts.md). Pull request text: "Writing", and "Pull requests" in [publication](publication.md) |
| `verifier` | "Check the change" in [verification](verification.md) | Critical: "Show that a test can fail" in [testing](testing.md) |
| `reviewer`, including rechecks | "Independent and specialist review" in [review](review.md). "Risk levels", "Select review lenses" and "Reassess the reviewed change" in [risk](risk.md). "Rely on recorded evidence" in [verification](verification.md) | Every review: the assigned [lens](risk.md#select-review-lenses) files. Follow-up: "Review scope", and "Renew evidence" in [verification](verification.md). Architecture lens: "Engineering principles" and, for code, "Coding conventions" in [implementation](implementation.md) |
| `synthesizer` | "Synthesis and review disposition" in [review](review.md) | – |
| `artifact-writer` | "Writing" in [artifacts](artifacts.md) | The template for the text, if adopted. Issue or issue comment: "Issue body and comments" in [publication](publication.md). Pull request: "Pull requests" in the same file. Results and review summaries: "Documentation and work records" in artifacts. Decision brief: the `SKILL.md` file of `review-artifact`, by path, because agents cannot start that skill themselves |
| `publisher` | The section of [publication](publication.md) for its action | Anything touching an issue: "Issue body and comments". Anything touching a pull request: "Auto-merge safeguards" |

## Inputs and limits

Include the limits in the brief.

| Role | Give | Limits |
| --- | --- | --- |
| Planner | Request, constraints, known decisions, related work | Propose only. Do not edit, approve or publish |
| Classifier | Diff, revision, affected dependencies, approved scope in one or two lines | Do not give or link the planned level or rationale |
| Implementer | Approved plan, criteria, invariants, risk level, checks to run, worktree path if it exists | Commit locally. Do not push. If the plan no longer works, stop and explain why |
| Fix worker | Blocking findings and any advisory ones the human asked to fix, revision, affected criteria, worktree path | Fix only those findings. Same limits as the implementer |
| Verifier | Exact checks, including those the risk level requires, criteria, revision, diff, implementer's evidence as claims | Report failures. Never fix them |
| Reviewer | Criteria, diff, revision, dependencies, constraints, risk level and rationale, the CI run, recorded proof and other check results. Follow-up: also the prior revision and reports, changes since, open findings, and which evidence still holds and why | Do not give self-review conclusions or peer findings. Label focus notes as starting points, not limits |
| Synthesizer | Every full report, revision, criteria, assigned lenses | Do not fix or approve |
| Artifact writer | Source records, audience, purpose, template | Keep meaning, results, IDs, severity and uncertainty. Report conflicts. Link original evidence and leave it unchanged |
| Publisher | Finished text, exact target, expected commit, approval record, batch | Post the text unchanged, filling only marked links, IDs and results copied from the named reports. If the brief does not include the approval record, stop, even if one exists elsewhere. If the commit, target or its current text, or approval does not match, stop |

## When to use each worker

Before asking for initial approval, list the planned workers. If they look out
of proportion to the change, offer a lighter route and say what it gives up.

- **Reviewer.** One at Standard and Elevated, and a fresh one to recheck a fix
  and its effects. See [risk levels](risk.md#risk-levels) before adding another.
- **Classifier.** At Critical, or when a rating is disputed.
- **Verifier.** At Critical, or for a check that the reviewer cannot run.
- **Synthesizer.** At Critical, or when reports conflict. Otherwise the
  orchestrator combines the reports, and cannot dismiss or downgrade a blocking
  finding.
- **Artifact writer.** For the decision brief at Critical, or when a human asks.
  Otherwise the planner writes the issue and plan, the implementer writes the
  pull request text, and the orchestrator writes the rest.
- **Publisher.** Only when the orchestrator cannot publish, or a human asks.
  Give it one batch per dispatch, and send a merge separately, after final
  approval.

## Worker settings

Use preferred settings when available, otherwise permitted alternatives or host
defaults. Check the actual provider, model and effort in trusted metadata, and
record Preferred, Fallback or Unverified. A settings gap alone never blocks
work.

## Coordinate assignments

Only the orchestrator defines and assigns tasks. The planner may propose them.

- Before dispatch, record each task's objective, role, inputs, dependencies,
  constraints and expected evidence. Dispatch it only once its dependencies are
  accepted.
- Keep one current attempt per task. A retry or new owner gets a new attempt.
  Never accept late work from the old one.
- Accept work only from the current attempt's recorded owner, after checking its
  evidence yourself at the current revision.
- Blocked and Needs decision leave the task open.
- If evidence goes missing or stale, reopen the task and anything that depends
  on it.
- Finished work is not accepted work. Neither one is human approval.

## Live reporting

Before every dispatch, including planning, and before every acceptance, follow
"Host dispatch and reporting" in `docs/monitor.md`:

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
