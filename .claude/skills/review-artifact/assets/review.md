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

## Why this matters

{In one everyday-language sentence, name who benefits and what gets easier.}

## Overview

{Briefly explain the approach, key design choices, relevant preserved behavior
and where to focus. Add to the previous layer. Avoid repeating attention items.}

## How the components interact

{Explain relevant responsibilities and actual component boundaries. Replace
example diagrams with change-specific diagrams when useful. Omit inapplicable
sections and diagrams.}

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

## End-to-end walkthrough

{Trace one concrete action from its trigger through relevant steps to the
observable outcome. Include a meaningful failure path and recovery where
applicable. Distinguish intended behavior from verified outcomes and name
evidence gaps. Omit this section when it adds no useful detail.}

```mermaid
sequenceDiagram
    Caller->>Service: Submit request
    Service->>Store: Query records
    alt Query succeeds
        Store-->>Service: Matching records
        Service-->>Caller: Return result
    else Store unavailable
        Store-->>Service: Query failed
        Service-->>Caller: Return retryable error
    end
```

## User stories

- **{US ID}** {agreed story}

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
