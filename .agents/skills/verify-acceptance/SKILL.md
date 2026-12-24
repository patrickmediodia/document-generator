---
name: verify-acceptance
description: Verify acceptance criteria and applicable invariants against current evidence, trace user stories to criteria, and identify gaps and next checks. Invoke explicitly to assess a change or handoff against its agreed requirements.
disable-model-invocation: true
---

# Verify acceptance

To prepare:

- Use the agreed issue or work record, the change under assessment, and
  available verification evidence.
- Follow the project's `AGENTS.md` and the assigned scope. As a worker, use the
  reading in your brief. If invoked directly, use the routes in
  `.workflow-kit/workflow/README.md`.

This assessment works independently of custom agent roles.

1. Identify the agreed stories (US), acceptance criteria (AC), and invariants
   (INV). Preserve their IDs and wording. Map each story to its criteria from
   the agreed requirements. Flag missing or ambiguous mappings and explain any
   invariants excluded as inapplicable.
2. Identify the assessed revision, including any uncommitted changes relevant to
   the assessment. Inspect the evidence and its provenance. Check whether it
   actually addresses each requirement and corresponds to the assessed change.
   When a necessary check is available and within the assigned permissions, run
   it and capture its result. Flag missing or stale evidence as unverified.
3. Assess every AC and applicable INV individually:
   - **Pass** when current evidence demonstrates the required outcome.
   - **Fail** when current evidence demonstrates an unmet requirement.
   - **Unverified** when evidence is absent, stale, inconclusive or cannot be
     tied to the assessed change. A claimed pass without supporting evidence
     is unverified.

Report the following. Use a table for a standalone assessment or worker handoff
where useful.

- The assessed revision where available
- The story-to-criterion mapping
- Individual AC and applicable INV results. For each result, cite the actual
  check, observation or evidence link and its revision where available
- An explanation of missing mappings, unresolved gaps and the next check needed
  for each

Account for relevant unverified and failing requirements when reporting
readiness.

When returning the assessment:

- Keep assessment results separate from human approvals and independent review
  verdicts.
- For an assigned worker handoff, return the evidence within scope in natural
  language following `.workflow-kit/workflow/handoff.md`.

The project's existing verification, review and approval requirements continue
to apply. The skill itself grants no permission to modify work records, publish
or approve changes.
