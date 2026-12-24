---
name: review-overview
description: Write a short introduction for a reviewer explaining why a change matters, what changes and where to focus. Invoke explicitly to orient a reviewer using the agreed requirements and current evidence.
disable-model-invocation: true
---

# Give the reviewer the context

To prepare:

- Use the agreed issue or existing work record, the plan, the assigned review
  scope, the change and the evidence under review.
- Follow the project's `AGENTS.md` and applicable review requirements. As a
  worker, use the reading in your brief. If invoked directly, use the routes in
  `.workflow-kit/workflow/README.md`.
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

- Keep conflicting, inaccessible or unapproved changes unresolved and flag them
  to the orchestrator.
- Distinguish evidence about the current diff, historical results from earlier
  revisions and requests for additional scope.

Use progressive disclosure so the reviewer can understand the change at a
glance and explore it in more depth as needed. By default, write just a few
sentences covering the first two layers.

- **Why this matters.** Start with one everyday-language sentence naming who
  benefits and what gets easier, capturing the problem and its cost in terms
  familiar to the reader.
- **Overview.** Explain how the proposed change helps, what behavior people
  depend on that it must preserve and where this reviewer should focus.
  Summarize relevant checks and flag material risks, advisories and evidence
  gaps within the assigned scope.

On request, provide either of these deeper layers directly, within the
assigned review scope.

- **How the components interact.** Explain relevant responsibilities, changed
  interfaces, exchanged data, side effects, failure behavior and recovery.
- **End-to-end walkthrough.** Trace a concrete action through the relevant
  steps to an observable outcome, including a meaningful failure path and
  recovery where applicable.

Use descriptive Markdown headings for longer explanations. Each layer should
add information. For simple changes, skip irrelevant detail and unnecessary
headings. Explain only interfaces and behavior that actually exist or are
explicitly proposed.

At every depth:

- Link to the agreed issue or work record, the plan and current evidence for
  material claims within the assigned scope and confidentiality requirements.
- Keep detailed results in their original reports.
- Distinguish expected outcomes from verified results.
- Treat missing, stale, inconclusive or revision-mismatched evidence as
  unverified and identify the gap when stating a result.

For an independent review:

- Keep other reviewers' conclusions, findings and synthesis private until the
  assigned reviewer has reached their own assessment.
- Extract neutral facts about the agreed change and its revision from permitted
  requirements, diff and verification evidence.
- Exclude peer conclusions and any links or references that expose them. If
  citing a controlling amendment or other source would expose peer conclusions,
  ask the orchestrator for a safe reference or excerpt and flag the citation gap
  privately.

Leave required reports and approval decisions to their assigned roles. Return
the introduction within the assigned scope. The skill grants no permission to
modify work records, publish, approve or merge changes.
