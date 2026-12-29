# Risk

## Risk levels

Assess impact and reversibility, and take the highest level that applies.

| Risk | Change | Minimum verification and review |
| --- | --- | --- |
| Lightweight | Small, reversible change within the [Lightweight limits](#lightweight-limits) | CI, and self-review covering the core and any triggered lenses. No workers |
| Standard | Bounded, compatible behavior change or substantial refactor | CI, and one fresh independent reviewer covering the core lenses and every triggered lens |
| Elevated | Breaking change, operational impact or change in authority | As Standard. The reviewer also assesses migration and rollback, and runs the most important check that CI cannot, usually a rollback rehearsal, in a throwaway copy |
| Critical | Irreversible change or severe impact | Everything in the list below |

A Critical change needs:

- a separate classifier
- a separate verifier who runs the full check suite, repeats the proof that new
  tests can fail, and rehearses migration and rollback
- a separate fresh reviewer for each core lens and each triggered lens
- one of those reviewers also assigned migration and rollback: the
  compatibility reviewer, or the architecture reviewer if compatibility is not
  triggered
- a fresh holistic reviewer, who gets all selected lens files and looks for
  interactions and gaps between the lenses
- a synthesizer and a decision brief
- explicit human approval immediately before each irreversible action

Self-review, mandatory project checks and stronger project requirements apply at
every level.

At Standard and Elevated:

- Add a reviewer or verifier only for a specific risk that one reviewer cannot
  assess well, or a check that the reviewer cannot run.
- The orchestrator decides whether to add one, and records the reason. It also
  records why when it declines a reviewer's request.

## Lightweight limits

A change is not Lightweight if it:

- changes behavior, a public contract, stored data or a third-party dependency
- changes permissions, credentials, security settings, CI, or rules that agents
  or approvers follow
- removes or weakens a test or check
- cannot be fully undone by a revert
- leaves you unsure

Version bumps, typos and corrections to outdated text usually qualify. Rate a
release edit on its diff.

## Select review lenses

Select from this list and table without opening the lens files.

Every change gets the three core lenses:

- [Requirements and correctness](lenses/correctness.md)
- [Architecture and maintainability](lenses/architecture.md)
- [Testing and verification](lenses/testing.md)

Add each specialist lens whose trigger applies to the change or its affected
dependencies.

| Specialist lens | Trigger: changes affecting |
| --- | --- |
| [Security and authority](lenses/security.md) | Permissions, credentials, trust boundaries, handling of untrusted inputs or approval gates |
| [Reliability and resilience](lenses/reliability.md) | Persistence, asynchronous operations, interruptions, retries or concurrency |
| [Compatibility and regression](lenses/compatibility.md) | Existing consumers of APIs, schemas, configuration or other shared contracts |
| [Performance and scalability](lenses/performance.md) | Critical paths or workloads whose resource consumption or latency could grow materially |
| [User experience and usability](lenses/usability.md) | How people use interfaces, CLIs, APIs, documentation or developer workflows |

Record the selected and excluded lenses, with reasons, in the plan. If a trigger
shows higher impact, reassess the risk level.

## Reassess the reviewed change

Rate the actual diff before final approval. Rate it again if a later change does
more than fix review findings.

Who rates:

- **Lightweight.** The orchestrator compares the diff with the
  [limits](#lightweight-limits).
- **Standard and Elevated.** The reviewer rates the diff before other review
  work, and treats the planned level as a claim to test.
- **Critical.** A separate classifier rates the diff.

A rating gives:

- the level, and why the next level up does not apply
- the triggered lenses, with reasons
- what could not be determined

Use the higher of the approved and rated levels. Keep the agreed minimum checks
and reviews, and meet any added ones.

- **Rated higher.** Apply the stricter checks and reviews without asking, and
  [renew affected evidence](verification.md#renew-evidence). Return to
  [initial approval](approvals.md#initial-approval) only if the change exceeds
  the approved mandate, is now Critical, or is now above Standard and the
  [orchestrator approved its plan](approvals.md#delegated-approval-of-ticket-plans).
- **Rated lower.** Keep the approved level unless the designated human agrees to
  lower it.
- **Disputed.** A reviewer or the orchestrator may disagree with a rating. The
  orchestrator then sends it to a separate classifier. Only the designated human
  can go below the higher rating.

Also:

- Cover each newly triggered lens, even if the level is unchanged.
- Rate a [feature branch](publication.md#feature-branches)'s final pull request
  no lower than its highest-rated ticket.
- Later changes to these rules do not reduce what a ticket already agreed,
  unless the designated human says so.
- Record the rating and why, lens changes, and required and completed reviews
  against the reviewed revision in the
  [work record](artifacts.md#documentation-and-work-records).

## Workflow Kit upgrades

Moving a managed installation to another release is Elevated, but needs no
planner. The orchestrator writes the short plan.

After [initial approval](approvals.md#initial-approval), one implementer and one
reviewer are enough if all of these are true:

- The project already uses the manager.
- `workflow-kit status` is clean before and after. Agree with the human how to
  resolve edited files first.
- The only other edits update project text or copied skills to match the
  release.
- CI passes.

The implementer records a rollback rehearsal in a throwaway clone, showing that
a revert restores the base exactly. The reviewer relies on that record and
checks that:

- the recorded commit is the release's approved commit
- previewing the same release again reports nothing to change
- project-owned edits are correct
- any new authority or approval rule in the release is named for the approver

Use the normal route in any of these cases:

- A condition above is not met.
- The upgrade replaces copied guidance for the first time.
- The upgrade changes application code, dependencies, CI, permissions or the
  format of saved workflow state.
