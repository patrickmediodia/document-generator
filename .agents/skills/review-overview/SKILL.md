---
name: review-overview
description: Write a short introduction for a reviewer explaining why a change matters, what changes and where to focus. Invoke explicitly to orient a reviewer using the agreed requirements and current evidence.
---

# Give the reviewer the context

Use the agreed issue or existing work record, the plan, the assigned review
scope, the change and the evidence under review. Follow the project's
`AGENTS.md` and applicable review requirements. For Workflow Kit, use the
required reading routes in `docs/workflow.md`. Identify the reviewed revision
(commit SHA where applicable, including relevant uncommitted changes).

Read the complete work record, including all pages of subsequent comments or
equivalent records. Reconcile the original agreed scope and requirements with
approved amendments, retaining unaffected requirements and citing the
controlling amendments. Keep conflicting, inaccessible or unapproved changes
unresolved and flag them to the orchestrator. Distinguish evidence about the
current diff, historical results from earlier revisions and requests for
additional scope.

Write a few sentences in plain language. Link to the agreed issue or work record,
the plan and current evidence for material claims. Keep detailed results in their
original reports.

- **Why this matters.** Name who has the problem, what gets in their way
  today and what that costs them.
- **What changes.** Explain how the proposed change helps. Use one concrete
  example if it makes the benefit clearer. Mention any behavior people
  depend on that the change must preserve.
- **What to review.** Name the most important question for this reviewer.
  Summarize relevant checks and flag material risks, advisories and evidence
  gaps within the assigned scope and confidentiality requirements. Distinguish
  expected outcomes from verified results. Treat missing, stale, inconclusive
  or revision-mismatched evidence as unverified. Identify the gap when stating
  a result.

For an independent review, keep other reviewers' conclusions, findings and
synthesis private until the assigned reviewer has reached their own assessment.
Extract neutral facts about the agreed change and its revision from permitted
requirements, diff and verification evidence. Exclude peer conclusions and any
links or references that expose them. If citing a controlling amendment or
other source would expose peer conclusions, ask the orchestrator for a safe
reference or excerpt and flag the citation gap privately. Leave required
reports and approval decisions to their assigned roles.

Return the introduction within the assigned scope. The skill grants no
permission to modify work records, publish, approve or merge changes.
