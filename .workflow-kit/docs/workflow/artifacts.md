# Artifacts and work records

## Writing

Keep documentation, issues, pull requests and comments clear, concise, and easy
to scan. Use plain language, avoid repetition, and include only the context and
examples readers need.

## Documentation and work records

Keep current project instructions, constraints and reusable guidance in the
repository, including useful architecture decision records, migration guides,
changelogs and explicitly requested deliverables. By default, keep task-specific
audit reports, test snapshots and review summaries out of the working tree.

Record research findings, decisions and rationale, audit results, verification
outcomes and review summaries on the corresponding GitHub issue, including the
reviewed commit SHA and links to supporting evidence where applicable. Follow
[issue body and comments](publication.md#issue-body-and-comments) for what goes
where. Cross-link the issue and pull request. Keep native reviews and approvals
on the pull request and link them from the issue. Without GitHub, use the
existing work record.

Review changed documentation for stale snapshots and broken references. Before
removing a historical report, verify that its evidence is accessible from the
work record, preserve any guidance still needed and update affected links.
Flag the proposed removal and keep it pending if the evidence is inaccessible.

## Ticket files

Use ticket-local IDs for user stories, acceptance criteria, invariants, tasks
and planned checks, whether recorded in an issue or its associated files.
Each ID must be unique within its ticket and artifact type, across all of the
ticket's files. For example, two separate tickets may each define `AC-001`,
but defining two acceptance criteria with that ID within the same ticket is
invalid, even when they appear in different files. Multiple references to the
same artifact are allowed.

Keep an artifact's ID stable when editing its content or reordering the
artifacts. Once an ID is retired, never assign it to another artifact.

Use the appropriate reference for the artifact's location.

| Reference | Meaning |
| --- | --- |
| `AC-001` | Criterion in the current ticket |
| `#38/AC-001` | Criterion in ticket #38 of the current repository |
| `owner/repo#38/AC-001` | Criterion in ticket #38 of the specified repository |

An unqualified reference to an artifact in another ticket is ambiguous. Use
the ticket prefix for cross-ticket references and include the repository
when referencing another repository. These are documentation conventions.
If you assign IDs to review findings, their scope remains local to the review
report.
