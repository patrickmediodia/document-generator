---
name: Task
about: Define the outcome, acceptance criteria and plan for a change.
---

<!-- For how to write and update this body, see "Issue body and comments" in
.workflow-kit/workflow/publication.md. -->

## Summary

<!-- Give the approver what they need to decide on this change. For what belongs
in the body and what in comments, see "What goes where" in
.workflow-kit/workflow/publication.md. -->

What users or maintainers gain from the change.

- **Risk (level and main risk):**
- **Cost:**
- **Irreversible steps:**
- **Depends on:**
- **Decisions for the approver:**

## Status

| Stage | <!-- The orchestrator sets this to a stage name from .workflow-kit/workflow/README.md. --> |
| --- | --- |
| **Waiting for** | |
| **Approvals** | <!-- Link each comment that records an initial or final approval. --> |
| **Pull request** | |
| **Parent issue (if any)** | |
| **Latest change** | <!-- Link the newest change comment. --> |

## User stories

- **US-001** As a ..., I want ..., so that ...

## Acceptance criteria

<!-- Write one testable outcome in each box, and include failure cases. For how
to number every ID in this issue, see "Ticket files" in .workflow-kit/workflow/artifacts.md.
For when to tick a box, see "Change the body" in .workflow-kit/workflow/publication.md. -->

- [ ] **AC-001** ...

## Invariants

<!-- List conditions that must stay true. Remove this section if there are
none. -->

- [ ] **INV-001** ...

## Scope

- In scope:
- Out of scope:
- Impact (consumers, compatibility and reversibility):

## Decisions

<!-- Give each current decision one sentence and link its comment. For what
stays in comments, see "What goes where" in .workflow-kit/workflow/publication.md. -->

- Decision (link to Change N)

## Human decisions

<!-- List each approval or choice that a human must make. For when to ask, see
"Initial approval", "Changes after approval", "Final approval", "Standing
approval for a feature branch" and "Delegated approval of ticket plans" in
.workflow-kit/workflow/approvals.md. -->

- Initial approval of the issue and plan
- Final approval before merge
- Standing approval for merges into a feature branch, if the approver wants one
- Delegated approval of a milestone's ticket plans, if the approver wants one
- Other decisions needed (who and when):

## Plan details

The approval also covers the folded sections below.

<details>
<summary><b>Risk and review</b> · level and reviewers</summary>

<br>

<!-- Give the level, why it applies and who reviews. For how to choose them, see
"Risk levels" and "Select review lenses" in .workflow-kit/workflow/risk.md. -->

- Risk and rationale:
- Required review:

| Lens | Selected | Reason |
| --- | --- | --- |
| | | |

</details>

<details>
<summary><b>Tasks</b> · number and short names</summary>

<br>

<!-- For each parent task, give its ID, title, outcome and completion criteria
above its child tasks. For what to plan for each child task, see "Draft the
plan" in .workflow-kit/workflow/planning.md. -->

**P-1 Outcome.** Done when ...

| Task | Work | Role | Depends on | Evidence |
| --- | --- | --- | --- | --- |
| **T-001** (P-1) | | | | |

**Inputs and constraints for T-001:** ...

</details>

<details>
<summary><b>Planned checks</b> · number of checks</summary>

<br>

<!-- Describe the checks for success, failure cases and regressions. -->

**CHECK-001: Title** (AC-001)

- ...

</details>

<details>
<summary><b>Migration and rollback</b> · short answer</summary>

<br>

<!-- Say how existing users or data move over, and how to undo the change.
Remove this section if neither applies. -->

- **Migration:** ...
- **Rollback:** ...

</details>
