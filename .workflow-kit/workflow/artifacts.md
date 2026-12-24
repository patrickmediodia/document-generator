# Artifacts and work records

## Writing

Keep documentation, issues, pull requests and comments clear, concise and easy
to scan. Use plain language, avoid repetition, and include only the context and
examples readers need.
Number steps whose order matters, and bullet separate rules. Keep reasoning as
prose.

## Documentation and work records

Keep current project instructions, constraints and reusable guidance in the
repository, including useful architecture decision records, migration guides,
changelogs and explicitly requested deliverables. By default, keep task-specific
audit reports, test snapshots and review summaries out of the working tree.

Record research, decisions and rationale, audit results, verification outcomes
and review summaries on the GitHub issue, with the reviewed commit SHA and
evidence links where applicable. For these records:

- Follow [issue body and comments](publication.md#issue-body-and-comments) for
  what goes where.
- Cross-link the issue and pull request.
- Keep native reviews and approvals on the pull request and link them from the
  issue.
- Without GitHub, use the existing work record.

Review changed documentation for stale snapshots and broken references. Before
removing a historical report:

- Verify that its evidence is accessible from the work record. If the evidence
  is inaccessible, flag the proposed removal and keep it pending.
- Preserve any guidance still needed.
- Update affected links.

## Ticket files

Give user stories, acceptance criteria, invariants, tasks and planned checks
ticket-local IDs, whether they are in the issue or its files. Each ID must be
unique within its ticket and artifact type, across all of the ticket's files.
Separate tickets may each define `AC-001`.

Keep an ID stable when its content or order changes. Never reuse a retired ID.

References to another ticket need its prefix:

| Reference | Meaning |
| --- | --- |
| `AC-001` | Criterion in the current ticket |
| `#38/AC-001` | Criterion in ticket #38 of the current repository |
| `owner/repo#38/AC-001` | Criterion in ticket #38 of the specified repository |

IDs for review findings are local to the review report.
