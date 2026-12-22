# Risk

## Risk levels

Assess impact and reversibility, and select the highest applicable risk level.

| Risk | Change | Minimum verification and review |
| --- | --- | --- |
| Lightweight | Small, reversible change preserving behavior and authority | Targeted checks and self-review |
| Standard | Bounded, compatible behavior change or substantial refactor | Relevant tests and one fresh independent reviewer |
| Elevated | Breaking change, operational impact or change in authority | Full check suite, one fresh independent reviewer plus relevant specialists, migration and rollback assessment |
| Critical | Irreversible change or severe impact | Elevated requirements, independent verification and explicit human approval before action |

Self-review, mandatory project checks and stronger project requirements apply
at every level.

## Reassess the reviewed change

Reassess risk from the final diff. Record risk and rationale changes, required
and completed reviews, verdicts, findings, gaps, decisions and approvals against
the reviewed revision in the
[work record](artifacts.md#documentation-and-work-records).
Retain the agreed minimum checks and reviews, meet new risk requirements and
[renew affected evidence](verification.md#renew-evidence).
