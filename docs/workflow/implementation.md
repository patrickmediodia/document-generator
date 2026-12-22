# Implementation

## Worktrees and branches

For Git repositories, use one dedicated worktree per group of related changes.
For numbered issues, name branches `<issue-id>-<issue-slug>` using the unpadded
numeric issue ID and a lowercase kebab-case slug, without a provider prefix
(for example, `12-document-cli-help`).

Inspect existing worktrees and their branches, and reuse the appropriate
worktree for the group if one exists. For a new group, confirm the branch name
and worktree path are unused. If a remote exists, identify the authoritative
remote, fetch its latest `main` and create the branch in a separate worktree
directly from that fetched revision (for example,
`git worktree add -b <branch> <path> origin/main` after fetching `main` from
`origin` and updating `origin/main`). If the repository is genuinely local-only,
confirm and use its local `main` revision. Keep work pending if remote authority
or the base cannot be confirmed, or if the required fetch fails. Use another
worktree for unrelated groups. If the starting checkout has unrelated staged,
modified or untracked files, leave them there. Resolve branch or path conflicts
within the project rules without forcing a checkout, resetting a branch or
transferring unrelated changes. Without Git, follow the established project
process and continue using the existing work record.

## Implement and update the plan

See [Choosing tests](testing.md#where-to-start) when adding or adapting tests.

Preserve behavior outside scope. Follow [verification](verification.md) for
self-review. Return to [planning](planning.md) for material scope or risk
changes and apply the [initial approval gate](approvals.md#initial-approval)
when the change exceeds the approved mandate. Record material decisions in
the plan and follow the [pull request rules](publication.md#pull-requests)
for the handoff.

Follow the planned [reuse decision](planning.md#reuse-or-implement-locally).
If its assumptions fail, revisit it under the
[existing change controls](approvals.md#changes-after-approval).

When using or changing a library integration, consult its official
documentation for the version in use as needed to confirm APIs, behavior,
constraints and recommended practices. Reuse applicable research from planning.

## HTTP API changes

Start with [openapi.yaml](../../openapi.yaml), using the
[OpenAPI 3.1 standard](https://spec.openapis.org/oas/v3.1.0.html). Review the
contract diff before implementing API changes. Identify changed operations,
request and response shapes, status codes and media types. Explicitly review
breaking changes with their affected consumers, migration and rollback plans.
Use the existing planning, risk and approval gates for any change in mandate.

Regenerate the committed Pydantic models and TypeScript types using the
[documented command](../../README.md#api-contract). Keep references within the
contract file. Generated files must be reproduced by the locked tools, so make
changes through the specification or generation tooling. Keep route handlers
and frontend runtime validation in handwritten code, using the generated
definitions at the API boundary. Treat incoming JSON as unvalidated data.

Add or update public-interface tests for the approved contract, applying TDD
for new behavior. Compare FastAPI's independently generated OpenAPI document
with the specification, check registered operations, and exercise actual
HTTP responses and consumer behavior, including relevant failure cases. Run
both the static generation check and the required test suites before handoff.

The generated Python model file has narrow exceptions for class docstrings
and direct symbol imports. Model docstrings affect the published schema, so
model descriptions come from OpenAPI. The generator emits direct symbol
imports. Keep other style and strict type checks enabled and review these
exceptions whenever generation changes.

## Coding conventions

### Python

Follow the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html).
Use four spaces, an 80-column target, type annotations, Google-style docstrings
and absolute module imports with qualified member references. Manually review
aliases, permitted exceptions and ambiguous or unresolved imports even when
lint passes. Check that aliases aid readability and exemptions for `typing`,
`typing_extensions` and `collections.abc` serve type checking. Maintain strict
typing, validate unvalidated JSON shapes and values before use and explain
targeted lint and type suppressions.

Run formatting, lint, type and test checks. Workflow Kit uses Ruff for
formatting and lint, Pylint to check imports, strict mypy and pytest, with
contributor dependencies locked through uv.

### Bash

Follow the [Google Shell Style Guide](https://google.github.io/styleguide/shellguide.html).
Use two-space indentation, descriptive names, quoted expansions and explicit
error handling. Use [ShellCheck](https://www.shellcheck.net/) for lint and
[shfmt](https://github.com/mvdan/sh) for formatting. Check formatting with
`shfmt -d -i 2 -ci -bn` to report differences without rewriting files. Review
shell semantics, quoting, failure handling and guide requirements beyond
what tooling can enforce. Check tracked shell scripts and Bash snippets in
CI workflows using the same local and CI gates.
