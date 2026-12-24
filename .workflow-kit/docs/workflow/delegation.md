# Delegation

## Worker separation

Assign each planning, implementation, verification, risk rating, review, fix,
recheck, synthesis, writing and publication step to a fresh worker.
[When to use each worker](#when-to-use-each-worker) says which steps a change
needs. Workers perform only their assigned step, following their brief and
role. One publication batch is one step. Creating the worktree is part of the
first implementation step. Checks run by a reviewer are part of that review.
The orchestrator checks gates and designated humans make approval decisions.

## Dispatch and handoff

Start each worker without your conversation history. Give it a brief
containing:

- Role, objective, scope and constraints
- Revision and working location
- Criteria and invariants
- Risk level (not for the classifier)
- Required reading, inputs and limits from the tables below
- Expected evidence

Use `.workflow-kit/templates/dispatch.md` if adopted, or a direct brief. Give file paths from
the project root, which start with `.workflow-kit/` in a managed installation.
When only part of a file is needed, say so in words, such as: Read only the
"Risk levels" section of the risk guide. File tools ignore `#section` links.

Tell the worker to open `AGENTS.md` only if its host does not load it. For a
detached or manual worker, also include the attempt ID and how to return the
reply.

For review, follow the [risk-based lens selection](risk.md#select-review-lenses)
and [review procedure](review.md#independent-and-specialist-review). Specify
the assigned lens file paths and require reviewers to read them. Supply the
shared change context and evidence, keeping current peer conclusions separate
until synthesis. Use the existing reviewer role for each specialist.

For follow-up review or recheck, the orchestrator derives each assignment
under the [review scope rules](review.md#review-scope) and
[evidence renewal rules](verification.md#renew-evidence). Supply the prior
reviewed revision, current revision, intervening diff, open findings and
affected dependencies, criteria, invariants and evidence. Identify the
previous reports and the rationale for evidence reuse or invalidation. Explain
any unavailable baseline and the resulting full review scope. Ensure the
assignments together cover the required review scope.

Every worker follows the [worker handoff](handoff.md) rules, whether the brief
is direct or uses the template.

## Worker reading

This table is the authority for worker reading. Every worker also reads the
[worker handoff](handoff.md) rules. Before dispatch, check the brief against
the table and add each "When it applies" item that fits.

| Role | Always | When it applies |
| --- | --- | --- |
| `planner` | [Planning](planning.md), except "Check the plan". "Risk levels" and "Select review lenses" in [risk](risk.md). "Ticket files" in [artifacts](artifacts.md) | The issue template, if adopted. New or changed issue: "Writing" in artifacts, and "Issue body and comments" in [publication](publication.md). Code: "Where to start" in [testing](testing.md). Architecture: "Engineering principles" in [implementation](implementation.md). New language or tooling: "Coding conventions" in the same file |
| `classifier` | "Risk levels" and "Select review lenses" in [risk](risk.md) | – |
| `implementer`, including fixes | "Implement and update the plan" in [implementation](implementation.md). "Check the change" in [verification](verification.md). The [correctness](lenses/correctness.md), [architecture](lenses/architecture.md) and [testing](lenses/testing.md) lenses | First on the ticket: "Worktrees and branches". Code: "Engineering principles", and "Coding conventions" (general and the languages changed). Tests: [testing](testing.md). Documentation: "Writing" and "Documentation and work records" in [artifacts](artifacts.md). Pull request text: "Writing", and "Pull requests" in [publication](publication.md). Lightweight: triggered specialist lenses |
| `verifier`, including rechecks | "Check the change" in [verification](verification.md) | Recheck: "Renew evidence" |
| `reviewer` | "Independent and specialist review" in [review](review.md) | Every review: the assigned [lens](risk.md#select-review-lenses) files. Follow-up: "Review scope", and "Renew evidence" in [verification](verification.md). Architecture lens: "Engineering principles" and, for code, "Coding conventions" in [implementation](implementation.md) |
| `synthesizer` | "Synthesis and review disposition" in [review](review.md) | – |
| `artifact-writer` | "Writing" in [artifacts](artifacts.md) | The template for the text, if adopted. Issue or issue comment: "Issue body and comments" in [publication](publication.md). Pull request: "Pull requests" in the same file. Results and review summaries: "Documentation and work records" in artifacts. Decision brief: the `SKILL.md` file of `review-artifact`, by path, because agents cannot start that skill themselves |
| `publisher` | The section of [publication](publication.md) for its action | Anything touching an issue: "Issue body and comments". Anything touching a pull request: "Auto-merge safeguards" |

## Inputs and limits

Include the limits in the brief. Projects without role files have no other
source for them.

| Role | Give | Limits |
| --- | --- | --- |
| Planner | Request, constraints, known decisions, related work | Propose only. Do not edit, approve or publish |
| Classifier | Diff, revision, affected dependencies, approved scope in one or two lines | Do not give or link the planned level or rationale |
| Implementer | Approved plan, criteria, invariants, risk level, checks to run, worktree path if it exists | Commit locally. Do not push. If the plan no longer works, stop and explain why |
| Fix worker | Blocking findings, revision, affected criteria, worktree path | Fix only those findings. Same limits as the implementer |
| Verifier | Exact checks, including those the risk level requires, criteria, revision, diff, implementer's evidence as claims | Report failures. Never fix them |
| Reviewer | Criteria, diff, revision, dependencies, constraints, risk level and rationale, check results | Do not give self-review conclusions or peer findings. Label focus notes as starting points, not limits |
| Synthesizer | Every full report, revision, criteria, assigned lenses | Do not fix or approve |
| Artifact writer | Source records, audience, purpose, template | Keep meaning, results, IDs, severity and uncertainty. Report conflicts. Link original evidence and leave it unchanged |
| Publisher | Finished text, exact target, expected commit, approval record, batch | Post the text unchanged, filling only marked links, IDs and results copied from the named reports. If the brief does not include the approval record, stop, even if one exists elsewhere. If the commit, target or its current text, or approval does not match, stop |

## When to use each worker

- **Classifier.** On every ticket, before review, or before final approval if
  the change is Lightweight. Use again for risk disputes, and for later changes
  that go beyond fixing review findings. See
  [reassess the reviewed change](risk.md#reassess-the-reviewed-change).
- **Verifier.** Always at Elevated and Critical. Below that, only when CI is
  absent or evidence is weak or hard to reproduce. Otherwise, renew evidence
  after a fix through CI and the follow-up review.
- **Synthesizer.** Only with more than one reviewer.
- **Artifact writer.** For the decision brief at Elevated and Critical, with any
  issue or pull request updates it needs, or when a human asks. Otherwise, the
  planner writes the issue and plan, the implementer writes the pull request
  text, and the orchestrator writes short change comments and review updates.
  Below Elevated, the review or synthesis report supports the final decision, or
  the check results if there was no independent review.
- **Publisher.** One batch per dispatch: the issue; push, pull request and
  results; each review round; or merge. Merge always follows final approval in
  a separate dispatch. Publish plan changes immediately when they must be
  recorded before work continues.

## Worker settings

Use preferred worker settings when available, otherwise permitted alternatives
or host defaults. The orchestrator verifies actual provider, model and effort
from trusted metadata. Record Preferred for verified preferred settings,
Fallback for a verified alternative or Unverified when settings cannot be
verified. Settings gaps alone neither block work nor require extra verification,
approval or manual handoff. Respect stronger project and host rules and any
one-provider council requirement.

## Coordinate assignments

The planner proposes the work breakdown and may draft ticket task IDs. The
orchestrator confirms them and assigns attempts. Only the orchestrator defines
membership, eligibility and assignments. In the durable work record, define
parents (stable ID, title, outcome, criteria) and their children (stable
run-wide task ID, title, objective, role, inputs, dependencies, constraints,
expected evidence) before dispatch. Each child belongs to one parent and counts
once in its parent and run. Keep [artifact IDs](artifacts.md#ticket-files)
stable and regroup only in a fresh run after reconciling outstanding work.

Dispatch eligible tasks only. Keep one current attempt per child. Durably bind
it (owner, globally unique UUID4, assignment revision) to its trusted session
or authenticated channel. Detached manual dispatch and reply envelopes carry
the UUID. Verify the sender against the recorded owner. On retry or owner
change, retire the old attempt, including silent ones, and issue a fresh UUID4
with an increased revision. Keep identity, settings, eligibility, decisions and
acceptance in the host's record. Workers need not repeat metadata.

Preserve the original handoff or an inspectable reference in the work record.
Resolve it against its current attempt binding, assignment, role and criteria.
The orchestrator interprets its meaning and independently checks the evidence
against the current work and revision. Record the resulting outcome (Completed,
Blocked or Needs decision), verdict if applicable, evidence and separate
acceptance decision in structured host-owned state, validated against the
current assignments and allowed state values. Blocked and Needs decision keep
the assigned work unresolved.

Keep acceptance pending while the binding, required facts or evidence are
missing, mismatched, conflicting, stale or unverified. Return previously
accepted work to pending when its evidence or binding is no longer valid,
including affected dependent work. Recheck prerequisites before
dispatch and acceptance. Recheck identity if inspection could outlive the
attempt and serialize reassignment with acceptance. When all children are
done, parent worker progress is complete. Acceptance, review, publication and
human approval have separate gates. A handoff or monitor report conveys no
human approval.

## Live reporting

Every orchestrated run requires the orchestrator or adapter to publish and
verify the ordered manifest and current reports at `<root>/<run_id>/state.json`
through the shared Linux writer. The viewer is optional.

Use the matching `docs/monitor.md` in the approved Workflow Kit checkout or
verified archive outside the adopting project. The orchestrator or adapter
follows its procedure. Workers do not need the guide.

- Before any dispatch (including planning), confirm writer readiness and
  publish and verify the current manifest. Extend known work as needed.
- Capture actual lifecycle events and publish reports based on observed events
  and interpreted handoffs. Retain exact pending intent with the private
  assignment and decision record across restart. Reconcile pending manifest
  and attempt requests before dispatch, further reporting or reassignment.
- Verify the saved current handoff and independently inspect its evidence
  before acceptance or dependent work.

Keep affected work pending if tools or writer are unavailable, existing state
is missing, invalid or unsafe, or publication or verification fails or is
uncertain. Follow the guide's recovery procedure. Publish only through the
writer. A work record alone is insufficient.

## Worker unavailability

Arrange manual separate-worker handoffs when sub-agents are unavailable, or
keep the step pending. Apply the same binding, publication and verification
requirements to manual assignments.
