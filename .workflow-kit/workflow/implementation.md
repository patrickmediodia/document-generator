# Implementation

## Worktrees and branches

The first implementer on a ticket creates the worktree, or reuses the group's
existing one, and reports its absolute path and branch. Later workers get that
path from the orchestrator and skip this section.

Use one dedicated worktree per group of related changes. To set one up:

1. Inspect existing worktrees and their branches. If the group has one, reuse it
   and skip the remaining steps.
2. Name the branch `<issue-id>-<issue-slug>` for a numbered issue: unpadded
   number, lowercase kebab-case slug, no provider prefix (for example,
   `12-document-cli-help`).
3. Confirm the branch name and worktree path are unused.
4. Identify the authoritative remote and fetch its latest `main`. If the
   repository is genuinely local-only, confirm and use its local `main`.
5. Create the branch in a separate worktree from that revision (for example,
   `git worktree add -b <branch> <path> origin/main` after updating
   `origin/main`).

Throughout:

- Keep work pending if the fetch fails or the remote authority or base cannot be
  confirmed.
- Leave unrelated staged, modified or untracked files where they are.
- Resolve branch or path conflicts within project rules. Never force a checkout,
  reset a branch or move unrelated changes.
- Follow the project's process and existing work record if there is no Git.

## Implement and update the plan

- Make only the approved change. Preserve behavior outside scope.
- Consult a library's official documentation for the version in use, as needed,
  when using or changing its integration. Reuse research from planning.
- See [Choosing tests](testing.md#where-to-start) when adding or adapting tests,
  and [show that they can fail](testing.md#show-that-a-test-can-fail).
- Self-review under [check the change](verification.md#check-the-change).
- Commit locally. Do not push.
- Stop and report why if the approved plan or its
  [reuse decision](planning.md#reuse-or-implement-locally) no longer works. Do
  not redesign it.
- Report material decisions and deviations in your handoff.
- Include pull request text if your brief asks for it. Say whether the real app
  was run, and mark where links and later results go.

## Engineering principles

Apply these in design, code and review, balanced against requirements and
project conventions:

- SOLID, single source of truth, separation of concerns, principle of least
  astonishment and composition over inheritance.
- **DRY.** Extract shared behavior only when its uses have the same meaning.
- **KISS and YAGNI.** Add abstractions only for present requirements.
- **Dependency injection.** Pass in clients, configuration and clocks
  explicitly. Assemble them at entry points.
- **Fail fast.** Validate inputs and preconditions before side effects. Give
  actionable errors and keep state consistent.
- **Boy Scout rule.** Make only small, relevant cleanups within the approved
  scope that preserve behavior. Propose wider ones separately.

## Coding conventions

Every programming or scripting language, including embedded scripts, needs these
documented and in place from its introduction:

- A named, linked style guide
- A linter and any available formatter, configured to match the guide and
  project conventions
- How review covers any gap left by the formatter
- Compatible tool versions or locked dependencies
- Reproducible local check commands, also run as blocking CI jobs

When changing code:

- Preserve stricter project requirements.
- Run required checks before handoff with the project's configured tools and any
  locked dependencies.
- Include human review of exceptions and rules the tools cannot enforce.
- Explain targeted suppressions.
- Never write comments or docstrings about history or backwards compatibility.
  Describe what the code does now. History belongs in Git and the work record.

### Python

Follow the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html).

- Use four spaces, an 80-column target, type annotations, Google-style
  docstrings and absolute module imports with qualified member references.
- Keep typing strict.
- Validate JSON shapes and values before use.
- Review permitted exceptions and ambiguous or unresolved imports manually, even
  when lint passes.
- Check that aliases aid readability, and that exemptions for `typing`,
  `typing_extensions` and `collections.abc` serve type checking.

### Bash

Follow the [Google Shell Style Guide](https://google.github.io/styleguide/shellguide.html).

- Use two-space indentation, descriptive names, quoted expansions and explicit
  error handling.
- Lint tracked scripts and Bash in CI workflows with
  [ShellCheck](https://www.shellcheck.net/).
- Check formatting without rewriting files, using
  [shfmt](https://github.com/mvdan/sh): `shfmt -d -i 2 -ci -bn`.
- Review shell semantics, quoting and failure handling.
