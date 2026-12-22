# Risk

## Risk levels

Assess impact and reversibility, and select the highest applicable risk level.

| Risk | Change | Minimum verification and review |
| --- | --- | --- |
| Lightweight | Small, reversible change preserving behavior and authority | Targeted checks and self-review covering the core lenses |
| Standard | Bounded, compatible behavior change or substantial refactor | Relevant tests, one fresh independent reviewer covering all core lenses and a fresh specialist per triggered lens |
| Elevated | Breaking change, operational impact or change in authority | Full check suite, a separate fresh independent reviewer per core lens and per triggered specialist lens, migration and rollback assessment |
| Critical | Irreversible change or severe impact | Elevated requirements, a fresh independent holistic reviewer examining interactions across the selected lenses, independent verification and explicit human approval before action |

Self-review, mandatory project checks and stronger project requirements apply
at every level.

## Select review lenses

Use the three core lenses for every change.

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
its Elevated assignments.

Follow the [review procedure](review.md) for assignments, independence,
scope and synthesis.

## Reassess the reviewed change

Reassess risk and lens selection against the actual diff before review and
again from the final diff, including newly applicable triggers and their
effects on assignments. Record risk and lens selection rationale, changes,
required and completed reviews, verdicts, findings, gaps, decisions and
approvals against the reviewed revision in the
[work record](artifacts.md#documentation-and-work-records).
Retain the agreed minimum checks and reviews, meet new risk requirements and
[renew affected evidence](verification.md#renew-evidence).
