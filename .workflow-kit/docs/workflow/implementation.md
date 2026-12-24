# Implementation

## Worktrees and branches

The first implementer on a ticket creates the worktree, or reuses the group's
existing one, and reports its absolute path and branch. The orchestrator gives
that path to later workers, who do not need this section.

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

Make only the approved change and preserve behavior outside scope. Self-review
it under [check the change](verification.md#check-the-change). Commit locally
and do not push. If the approved plan or its
[reuse decision](planning.md#reuse-or-implement-locally) no longer works, stop
and report why. Do not redesign it. Report material decisions and deviations in
your handoff. If your brief asks for pull request text, include it, say whether
the real app was run, and mark where links and later results go. The
orchestrator handles
[changes after approval](approvals.md#changes-after-approval) and has them
recorded.

When using or changing a library integration, consult its official
documentation for the version in use as needed to confirm APIs, behavior,
constraints and recommended practices. Reuse applicable research from planning.

## Engineering principles

Apply these principles in design, implementation and review, balancing them
against the actual requirements and established project conventions.

- **DRY (Don't Repeat Yourself).** Centralize repeated knowledge and business
  rules. Extract shared behavior when genuine uses have the same semantics.
- **KISS (Keep It Simple, Stupid).** Prefer direct control flow, clear names
  and the simplest design that meets the requirements and handles failures.
- **Dependency injection.** Supply required clients, configuration, clocks
  and other external dependencies through explicit parameters. Assemble them
  at entry points so callers and tests can choose suitable implementations.
- **YAGNI (You Aren't Gonna Need It).** Introduce abstractions, extension
  points and infrastructure when present requirements justify them.
- **Single source of truth.** Give each shared rule, value or state one
  authoritative definition. Derive other representations from it.
- **Separation of concerns.** Keep responsibilities such as domain rules,
  persistence and presentation at clear boundaries with explicit contracts.
- **SOLID.** Apply these design principles at appropriate boundaries.
  - **Single responsibility.** Give each function, module or class a cohesive
    responsibility and a clear reason to change.
  - **Open/closed.** Where an extension point is justified, allow new
    behavior through its stable contract while preserving existing behavior.
  - **Liskov substitution.** Ensure interchangeable implementations honor
    the promised inputs, outputs, invariants and failure behavior.
  - **Interface segregation.** Give callers focused interfaces containing
    only the operations they need.
  - **Dependency inversion.** Have high-level policy depend on contracts
    independent of infrastructure. Keep concrete choices at entry points.
- **Fail fast.** Validate required inputs, configuration and preconditions
  before side effects. Give actionable errors and preserve consistent state.
- **Principle of least astonishment.** Follow established conventions and
  make interface names, defaults and failure behavior predictable to callers.
- **Composition over inheritance.** Build behavior from cooperating
  functions and objects. Use inheritance when a genuine substitutable type
  relationship justifies it.
- **Boy Scout rule.** Leave the code you touch easier to understand and
  maintain. Make small, relevant cleanups within the approved scope, preserve
  behavior and propose wider cleanup separately.

## Coding conventions

For every programming or scripting language, including embedded scripts,
document a named and linked style guide, an aligned linter, a formatter where
available, compatible tool versions or locked dependencies, and reproducible
local check commands. Configure the tools according to the guide and project
conventions and run the same checks as blocking CI jobs. Establish these
standards and checks when introducing a language. Document formatter gaps and
how review covers them.

Preserve stricter project requirements. Run required checks before handoff
using the project's configured tools and locked dependencies where available.
Include human review of exceptions and rules the tools cannot enforce, and
explain targeted suppressions.

### Python

Follow the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html).
Use four spaces, an 80-column target, type annotations, Google-style docstrings
and absolute module imports with qualified member references. Maintain strict
typing and validate unvalidated JSON shapes and values before use.
Manually review aliases, permitted exceptions and ambiguous or unresolved
imports even when lint passes. Check that aliases aid readability and
exemptions for `typing`, `typing_extensions` and `collections.abc` serve type
checking. Required checks cover formatting, lint, types and tests.

### Bash

Follow the [Google Shell Style Guide](https://google.github.io/styleguide/shellguide.html).
Use two-space indentation, descriptive names, quoted expansions and explicit
error handling. Lint tracked shell scripts and Bash snippets in CI workflows
with [ShellCheck](https://www.shellcheck.net/) and check formatting with
[shfmt](https://github.com/mvdan/sh). Use `shfmt -d -i 2 -ci -bn` to report
formatting differences without rewriting files. Review shell semantics,
quoting and failure handling.
