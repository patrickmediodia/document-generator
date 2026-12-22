# Review of {issue or work record ID and title}

**Decision requested** — {concise action for the designated human and reviewed revision}

## What needs your attention

{Keep only applicable bullets in this order. Link each to current evidence or
name its gap. Identify every failed or unverified mandatory AC and applicable
INV by ID, including those requiring human judgment. Use “Only the merge
decision remains.” only when merge is the requested decision, every required
check (including applicable publication checks), review, criterion and
applicable invariant has passed with current evidence, and nothing else needs
attention.}

- **Blocker** — {unmet requirement ID where applicable, owner, remedy and
  evidence or gap. For human judgment needed to resolve it, give the question,
  options, trade-offs and consequence here.}
- **Decision** — {specific question for the approver, options, trade-offs and
  consequence}
- **Risk** — {impact, mitigation and verification limits}
- **Awareness** — {important context requiring no action}

**Review outcome** — {reviewers’ verdicts, with reference to attention items
for any disagreements}

**Decision readiness** — {pending if any blocker remains, even with reviewer
approval; otherwise ready}

**Recommended action** — {wait for blockers to clear or state the next action}

## Overview

{Briefly explain what changes, who benefits and relevant preserved behavior.
Avoid repeating the summary items.}

## User stories

- **{US ID}** {agreed story}

## How the components interact

{Explain actual component boundaries. Replace example diagrams with
change-specific diagrams when useful. Omit inapplicable sections.}

```mermaid
flowchart LR
    Caller -->|Request| Service
    Service -->|Query| Store
    Store -->|Records| Service
    Service -->|Result| Caller
```

| Interface | Inputs | Outputs and side effects | Failure and recovery |
| --- | --- | --- | --- |
| {operation} | {accepted data} | {result and side effects} | {failure behavior and recovery} |

## Typical interaction

```mermaid
sequenceDiagram
    Caller->>Service: Submit request
    Service->>Store: Query records
    Store-->>Service: Matching records
    Service-->>Caller: Return result
```

## Acceptance criteria and applicable invariants

{Use the reconciled agreed requirements, including approved amendments. A
waiver alone does not establish a pass.}

| ID | Expected outcome | Result | Evidence or gap |
| --- | --- | --- | --- |
| {AC ID} | {agreed criterion} | {pass, fail or unverified} | {linked current evidence or named gap} |
| {INV ID} | {agreed invariant} | {pass, fail or unverified} | {linked current evidence or named gap} |

{Explain why any excluded invariant is inapplicable.}

## Required checks and review evidence

{Link the agreed issue or work record, controlling amendments, plan,
implementation handoff and review reports, including required synthesis.
List the required checks, their results and evidence for the reviewed revision,
including applicable publication checks. Name missing or unverified evidence.
Distinguish historical results and requests for additional scope from current
evidence. Retain detailed evidence and dispositions without repeating the
summary items.}

## Human decision history

{Preserve prior human decisions and their revision histories with relevant
evidence links. Record new decisions only when made by the designated human.
Remove sample content and omit empty sections from the completed brief.}
