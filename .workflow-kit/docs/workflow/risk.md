# Risk

## Risk levels

Assess impact and reversibility, and select the highest applicable risk level.

| Risk | Change | Minimum verification and review |
| --- | --- | --- |
| Lightweight | Small, reversible change preserving behavior and authority | Targeted checks and self-review covering the core lenses |
| Standard | Bounded, compatible behavior change or substantial refactor | Relevant tests, one fresh independent reviewer covering all core lenses, who [runs key checks](review.md#independent-and-specialist-review) unless current CI covers them, and a fresh specialist per triggered lens |
| Elevated | Breaking change, operational impact or change in authority | Full check suite run by a separate verifier, a separate fresh independent reviewer per core lens and per triggered specialist lens, and an assigned migration and rollback assessment |
| Critical | Irreversible change or severe impact | Elevated requirements, a fresh independent holistic reviewer examining interactions across the selected lenses, independent verification and explicit human approval before action |

Self-review, mandatory project checks and stronger project requirements apply
at every level.

## Select review lenses

Use the three core lenses for every change. Do not open lens files to select
lenses. The trigger table is enough.

- [Requirements and correctness](lenses/correctness.md)
- [Architecture and maintainability](lenses/architecture.md)
- [Testing and verification](lenses/testing.md)

Select every conditional lens whose trigger applies to the proposed change
or its affected dependencies. Several triggers can apply to the same change.

| Specialist lens | Trigger |
| --- | --- |
| [Security and authority](lenses/security.md) | Changes affecting permissions, credentials, trust boundaries, handling of untrusted inputs or approval gates |
| [Reliability and resilience](lenses/reliability.md) | Changes affecting persistence, asynchronous operations, interruptions, retries or concurrency |
| [Compatibility and regression](lenses/compatibility.md) | Changes affecting existing consumers of APIs, schemas, configuration or other shared contracts |
| [Performance and scalability](lenses/performance.md) | Changes affecting critical paths or workloads whose resource consumption or latency could grow materially |
| [User experience and usability](lenses/usability.md) | Changes affecting how people use interfaces, CLIs, APIs, documentation or developer workflows |

Record selected lenses and rationale, including the reasons for excluding
conditional lenses, in the plan. Select additional lenses when the change
warrants them. Reassess the risk level if a trigger exposes higher impact.
Use relevant conditional guidance in Lightweight self-review and assign
independent specialists at Standard and above according to the table.

For example, a Standard internal refactor with no triggered specialty needs
one independent reviewer covering the three core lenses. An Elevated change
to concurrent persistence that changes a shared schema needs three core
reviewers and separate reliability and compatibility reviewers, plus any
other triggered specialists. A Critical change adds the holistic review to
its Elevated assignments. Assign the migration and rollback assessment to the
compatibility reviewer. If that lens is not triggered, assign it to the
architecture reviewer.

Follow the [review procedure](review.md) for assignments, independence,
scope and synthesis.

## Reassess the reviewed change

A classifier rates the actual diff on every ticket before review, or before
final approval if the change is Lightweight. Rate again if a later change goes
beyond fixing review findings, or a reviewer flags higher risk. Before final
approval, the orchestrator confirms that the last rating still covers the final
diff. The classifier returns the level, why the next level up does not apply,
triggered lenses with reasons, and what it could not determine.

Use the higher of the approved and classified levels. Keep the agreed minimum
checks and reviews, meet any added ones and
[renew affected evidence](verification.md#renew-evidence). Add a reviewer for
each newly triggered lens, even if the level is unchanged.

- **Rated higher.** Apply the stricter checks automatically. Return to
  [initial approval](approvals.md#initial-approval) only if the change exceeds
  the approved mandate or the level is now Critical. The orchestrator cannot
  overrule the rating. If it disagrees, it asks the designated human.
- **Rated lower.** Keep the approved level unless the designated human agrees
  to lower it.
- **Reviewers.** Any reviewer may flag higher risk. Send the question to a
  classifier.

Record the rating and rationale, lens changes, required and completed reviews,
verdicts, findings, gaps, decisions and approvals against the reviewed revision
in the [work record](artifacts.md#documentation-and-work-records).
