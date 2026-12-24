---
name: review-artifact
description: Prepare or refresh a human-facing decision brief for a reviewed revision using the agreed requirements, implementation and review evidence. Invoke explicitly when preparing a human decision.
disable-model-invocation: true
---

# Prepare the human review

To prepare:

- Use the agreed issue or existing work record, agreed plan, reviewed revision,
  implementation handoff, required checks and required review reports.
- Follow the project's `AGENTS.md`, risk, verification, review and approval
  rules. As a worker, use the reading in your brief. If invoked directly, use
  the routes in `.workflow-kit/workflow/README.md`.
- Identify the reviewed revision (commit SHA where applicable, including
  relevant uncommitted changes).

Read the complete work record, including all pages of subsequent comments or
equivalent records:

- **If the issue body is kept current and comments log its changes,** start from
  the body, check that it reflects every approved change still in effect and use
  the comments for history and approvals. Report a missing change as unresolved.
  Do not reapply older changes to the body.
- **Otherwise,** reconcile the original agreed scope and requirements with
  approved amendments, retaining unaffected requirements and citing the
  controlling amendments.

In either case:

- Flag conflicting, inaccessible or unapproved changes as unresolved. Treat any
  resulting uncertainty about mandatory requirements or their evidence as a
  blocker and report it to the orchestrator.
- Distinguish evidence about the current diff, historical results from earlier
  revisions and requests for additional scope.
- Verify that evidence addresses the reconciled requirements and corresponds to
  the reviewed change.

For the review evidence:

- Use the verified synthesis when the project's rules require multiple
  reviewers. A single independent review suffices when that is the project's
  requirement.
- If required reviews or synthesis are missing, or their inputs do not
  correspond to the reviewed revision, report the gap or mismatch to the
  orchestrator for resolution. Any brief prepared before these conditions are
  resolved is pending.
- Treat missing, stale, inconclusive or mismatched evidence as unverified.

When writing the brief:

- Adapt the [Markdown template](assets/review.md) to return the brief for the
  orchestrator. Use the authorized destination if a file is requested.
- Link to the actual records (including the reviewed revisions) using durable
  links.
- When refreshing a brief, preserve all prior human decisions, their original
  revision history and supporting evidence. Record the new decision separately
  when the designated human makes it.

## What needs your attention

State the requested decision and its reviewed revision concisely at the top.
Immediately follow with this section. Use short bullets in the order below.
Omit empty categories. For each item, link to evidence or name the missing
evidence.

- **Blocker** — Identify every failed or unverified mandatory acceptance
  criterion (AC) and applicable invariant (INV) by ID, including any requiring
  a designated human's judgment. Give the owner, remedy and evidence or gap
  for each. Include unresolved blocking findings, missing required reviews or
  synthesis and failed or missing required checks. Include stale,
  inconclusive and revision-mismatched required evidence. For publication
  requirements applicable to the decision, ask the orchestrator to
  verify them and record the result in the PR or existing work record.
- **Decision** — Ask the designated approver a specific question. Explain
  the options, material trade-offs and the consequence of the choice. For
  judgment needed to resolve a blocker, include this information in that
  blocker.
- **Risk** — Describe what could go wrong, who would be affected and any
  mitigation. Flag verification limits even when they do not block merging.
- **Awareness** — Highlight material context that requires no action.

For the attention items, outcome, readiness and recommendation:

- Surface breaking changes, migrations, irreversible effects, material
  trade-offs and reviewer disagreements under the appropriate category. Explain
  how each disagreement was resolved or identify any remaining dissent and its
  disposition.
- Give the review outcome and a recommended next action before the explanation.
- Report readiness for the requested decision separately from the reviewers'
  verdicts. If a blocker remains, mark readiness pending and recommend waiting
  for its resolution even when all reviewers approve.
- Keep the outcome, readiness and recommendation concise, referring to attention
  items without listing them again.

Use “Only the merge decision remains.” in place of the bullets only when
merge is the requested decision, there is nothing else to flag and current
evidence confirms every required check, review and criterion passed, including
applicable invariants and publication requirements. Do not infer readiness from
reviewers' verdicts alone.

## Explain the change in layers

After the decision, attention items, outcome, readiness and recommendation,
use progressive disclosure so the human can read as much of the explanation
as needed.

- **Why this matters.** Start the explanation with one everyday-language
  sentence naming who benefits and what gets easier.
- **Overview.** Briefly explain the approach, important design choices,
  behavior the change preserves and where the human should focus.
- **How the components interact.** Explain actual component responsibilities
  and boundaries, changed interfaces, inputs, outputs, exchanged data,
  side effects, failure behavior and recovery.
- **End-to-end walkthrough.** Trace one concrete action from its trigger
  through relevant steps to an observable outcome. Include a meaningful
  failure path and recovery where applicable.

When writing the layers:

- Use descriptive Markdown headings.
- Make each layer add information and scale it to the complexity of the change.
  Omit irrelevant sections for simple changes.
- Where useful, replace the sample Mermaid diagrams with change-specific data
  flow and interaction diagrams. Label connections with the data or operation
  exchanged.
- Describe only actual or explicitly proposed components and interfaces.
- Distinguish intended behavior from verified outcomes and identify evidence
  gaps.

Provide the requested component or walkthrough detail directly if the human
asks for it, within the assigned review scope. Keep the full brief's required
decision information and evidence intact. Respect independent review
confidentiality requirements at every depth, including when sharing an excerpt.

## Complete the brief

- Preserve the agreed user story (US), acceptance criterion (AC) and applicable
  invariant (INV) IDs and wording. Identify any excluded invariants and explain
  their inapplicability.
- Report every AC and applicable INV as pass, fail or unverified. A pass
  requires current evidence demonstrating the expected outcome. A fail
  requires current evidence of an unmet requirement. Missing, stale,
  inconclusive or revision-mismatched evidence is unverified, as is a
  claimed pass unsupported by evidence. A waiver alone does not establish a
  pass. Link evidence or name the gap for each result. Keep failures and
  unverified results visible even when reviewers approve the implementation.
- Link the agreed issue or work record, controlling amendments, plan,
  implementation handoff, required checks (including applicable publication
  checks), review reports and required synthesis. Record check results and
  evidence gaps. Retain detailed evidence and dispositions without repeating
  the summary items elsewhere in the brief.
- Keep the recommendation separate from human decisions. Preserve existing
  decisions and their revisions when refreshing the brief. Leave new
  decisions for the designated human.

Before handing off:

- Reconcile the highlights, detailed results and required review evidence.
- Check links, diagram syntax where applicable, revision identity, criterion and
  invariant coverage (including all mandatory unresolved IDs among the
  blockers), check coverage and retained decision history.
- Replace all sample content and omit inapplicable sections.

Return the brief or authorized file path and unresolved conditions to the
orchestrator. The skill grants no permission to modify work records, publish,
approve or merge changes.
