# Risk

## Risk levels

Assess impact and reversibility, and select the highest applicable risk level.

| Risk | Change | Minimum verification and review |
| --- | --- | --- |
| Lightweight | Small, reversible change within the [Lightweight limits](#lightweight-limits) | CI, and self-review covering the core and any triggered lenses. No workers |
| Standard | Bounded, compatible behavior change or substantial refactor | CI, and one fresh independent reviewer covering the core lenses and every triggered lens |
| Elevated | Breaking change, operational impact or change in authority | As Standard. The reviewer also assesses migration and rollback, and runs the most important check that CI cannot, usually a rollback rehearsal |
| Critical | Irreversible change or severe impact | A separate classifier. A separate verifier who runs the full check suite, repeats the proof that new tests can fail, and rehearses migration and rollback. A separate fresh reviewer for each core lens and each triggered lens, one of them assigned the migration and rollback assessment. A fresh holistic reviewer for interactions across lenses. A synthesizer and a decision brief. Explicit human approval immediately before each irreversible action |

At Standard and Elevated, add a reviewer or verifier only for a specific risk
that one reviewer cannot assess well, or a check they cannot run:

- Record the reason.
- The orchestrator decides, and records why if it declines a reviewer's request.
- Let one added reviewer cover related lenses.

At every level:

- [CI and recorded proof](verification.md#rely-on-recorded-evidence) are
  evidence.
- Self-review, mandatory project checks and stronger project requirements apply.

## Lightweight limits

A change is not Lightweight if it:

- changes behavior, a public contract, stored data or a third-party dependency
- changes permissions, credentials, security settings, CI, or rules that agents
  or approvers follow
- removes or weakens a test or check
- cannot be fully undone by a revert
- leaves you unsure

Version bumps, typos and corrections to outdated text usually qualify. Rate a
release edit on its diff. Publishing has its own checks and approval.

## Select review lenses

Use the three core lenses for every change. Do not open lens files to select
lenses.

- [Requirements and correctness](lenses/correctness.md)
- [Architecture and maintainability](lenses/architecture.md)
- [Testing and verification](lenses/testing.md)

Select every specialist lens whose trigger applies to the proposed change or its
affected dependencies.

| Specialist lens | Trigger: changes affecting |
| --- | --- |
| [Security and authority](lenses/security.md) | Permissions, credentials, trust boundaries, handling of untrusted inputs or approval gates |
| [Reliability and resilience](lenses/reliability.md) | Persistence, asynchronous operations, interruptions, retries or concurrency |
| [Compatibility and regression](lenses/compatibility.md) | Existing consumers of APIs, schemas, configuration or other shared contracts |
| [Performance and scalability](lenses/performance.md) | Critical paths or workloads whose resource consumption or latency could grow materially |
| [User experience and usability](lenses/usability.md) | How people use interfaces, CLIs, APIs, documentation or developer workflows |

Once the lenses are selected:

- Record the selected and excluded lenses with reasons in the plan.
- Reassess the risk level if a trigger exposes higher impact.
- At Critical, assign the migration and rollback assessment to the compatibility
  reviewer, or to the architecture reviewer if compatibility is not triggered.

## Reassess the reviewed change

Rate the actual diff before final approval.

- **Lightweight.** The orchestrator compares the final diff with the
  [limits](#lightweight-limits).
- **Standard and Elevated.** The reviewer rates the diff first, treating the
  planned level as a claim to test.
- **Critical, or a disputed rating.** A separate classifier rates it.

Rate again if a later change goes beyond fixing review findings. A rating gives
the level, why the next level up does not apply, triggered lenses with reasons,
and what could not be determined.

Use the higher of the approved and rated levels:

- Keep the agreed minimum checks and reviews, meet any added ones and
  [renew affected evidence](verification.md#renew-evidence).
- Cover each newly triggered lens, even if the level is unchanged.
- Later changes to these rules do not reduce what a ticket already agreed,
  unless the designated human says so.

Then follow each case that applies:

- **Rated higher.** Apply the stricter checks automatically. Return to
  [initial approval](approvals.md#initial-approval) only if the change exceeds
  the approved mandate or the level is now Critical.
- **Rated lower.** Keep the approved level unless the designated human agrees
  to lower it.
- **Disputed.** If a reviewer or the orchestrator disagrees with a rating, send
  it to a classifier. Only the designated human can go below the higher rating.

Record the rating and rationale, lens changes, required and completed reviews,
verdicts, findings, gaps, decisions and approvals against the reviewed revision
in the [work record](artifacts.md#documentation-and-work-records).

## Workflow Kit upgrades

Moving a managed installation to another release is Elevated, but needs no
planner. The orchestrator writes the short plan. After
[initial approval](approvals.md#initial-approval), one implementer and one
reviewer are enough if:

- the project already uses the manager, and `workflow-kit status` is clean
  before and after. Agree with the human how to resolve edited files first. The
  route applies once `status` is clean.
- the only other edits update project text or copied skills to match the release
- CI passes

The implementer records a rollback rehearsal in a throwaway clone, showing that
reverting the change restores the base exactly. The reviewer uses that record
instead of repeating it. The reviewer checks that:

- the recorded commit is the release's approved commit
- previewing the same release again reports nothing to change, which compares
  the installed files with the release
- project-owned edits are correct
- any new authority or approval rule in the release is named for the approver

Use the normal route in any of these cases:

- any condition fails
- copied guidance is being replaced for the first time
- the upgrade changes application code, dependencies, CI, permissions or the
  format of saved workflow state
