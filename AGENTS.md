# Working on this project

## HTTP API contract

The root [OpenAPI 3.1 specification](openapi.yaml) is the authoritative API
contract for both applications. Define and review contract changes before
implementing the API, and explicitly review breaking changes and their impact
on consumers. Follow the [spec-first workflow](docs/http-api.md) for
generation, integration and contract testing. Commit generated models and
types, and regenerate them from the specification whenever they need to change.

## Coding conventions

### Frontend

- Follow Google's TypeScript conventions when editing `.ts` or `.tsx` files. Use
  two-space indentation, single quotes, semicolons, and named exports for
  application code. [Google TypeScript Style Guide](https://google.github.io/styleguide/tsguide.html)
- Keep TypeScript strict, including `noUncheckedIndexedAccess` and
  `exactOptionalPropertyTypes`. Treat unvalidated API data as `unknown` and narrow it
  before use. Use `import type` for imports used only as types.
- Use shadcn/ui for shared UI components. Keep them in
  `frontend/src/components/ui/` and use the theme tokens in
  `frontend/src/styles.css`. When adding or changing a shadcn component, consult
  the [upstream shadcn agent skill](https://raw.githubusercontent.com/shadcn-ui/ui/main/skills/shadcn/SKILL.md).

### Backend

- Follow Google's Python conventions when editing `.py` files. Use four-space
  indentation, type annotations and Google-style docstrings. Review changes
  against the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html).
  The [Pylint plugin](scripts/pylint_plugins/README.md)
  flags direct imports of resolved nonmodule symbols. Review unresolved
  imports, alias choices and typing exemptions even when lint passes.
- Treat unvalidated JSON as `object` and check its shape and values before use.
  Even with [strict mypy](backend/pyproject.toml) (`disallow_any_explicit`,
  `ignore-without-code`), `response.json()` can still yield an inferred `Any`.

### Development tooling

Frontend checks use ESLint, Prettier and strict TypeScript with the
[locked npm dependencies](frontend/package-lock.json). Python checks use Ruff,
Pylint and strict mypy with the [locked uv dependencies](backend/uv.lock).
Limit nesting and document actual returns and raised exceptions. The separate
Ruff preview lint pass checks these rules (`PLR1702`, `DOC201`, `DOC501`).
Do not use `noqa` directives in Python source or stubs.

Follow the [Google Shell Style Guide](https://google.github.io/styleguide/shellguide.html)
and the [shell conventions](.workflow-kit/docs/workflow/implementation.md#bash)
in the workflow. Preserve POSIX shell compatibility for scripts using
`#!/bin/sh`. ShellCheck and shfmt check tracked shell scripts
in their interpreter dialect and Bash run steps in GitHub Actions workflows.
Review shell semantics, workflow expressions and any unsupported shell or
workflow format manually. The [locked uv dependencies](backend/uv.lock)
include the shell tools and the YAML parser and type stubs.

Follow the [Bazel Starlark style guide](https://bazel.build/rules/bzl-style)
for `.codex/rules/*.rules`, with Ruff's keyword spacing and an 80-column target.
Keep these files to literal `prefix_rule` calls with explicit keyword arguments,
a subset that Python's parser accepts. The locked Ruff formatter and
[targeted lint rules](README.md#check-one-stack) check them locally and in CI.
Review the command authority granted by each rule manually.

Stage new files before running checks that use Git's tracked file list.
Keep tests in the [documented discovery scopes](README.md#check-the-code) so
the same local and CI jobs run them. Review runner discovery and exclusions
when adding suites or changing test configuration.

## Project implementation and checks

Use test-driven development (TDD) for new behavior and bug fixes. Write one
test through a public interface and confirm it fails for the expected reason.
Make the smallest change that passes the test, then refactor with tests green.
Repeat for each behavior. Keep tests deterministic and independent. Record
the failing and passing results in the issue or explain any exception there.

Before handoff, run the required checks from the repository root.

- Run `./scripts/check-static.sh` for ESLint, Prettier, strict TypeScript,
  Ruff lint and formatting, strict mypy, Pylint, ShellCheck, shfmt,
  Codex rules, Python directive, test-scope and API contract generation checks.
  For Python alone, follow the
  [checker, Ruff, mypy and plugin-enabled Pylint commands](README.md#check-one-stack).
- Run `./scripts/test-unit.sh` for Vitest and pytest, including the Pylint
  plugin's CLI tests and the tooling checker tests.
- For changes affecting the browser, API integration or browser tests, also
  run `./scripts/test-browser.sh`. See the [browser setup](README.md#browser-tests)
  and record the seed for any failure.

Rerun affected checks after edits. Record commands, results and the reviewed
revision in the pull request or work record. Keep work pending if any required
check fails or has not run.

## Project review standard

Apply [Google's code review standard](https://google.github.io/eng-practices/review/reviewer/standard.html).
Favor approval when the change improves overall code health and meets the
review requirements. Personal preferences and optional polish never block
approval. Accept the author's choice among equally sound designs.

1. Start with the purpose and design. [Read the full diff in context](https://google.github.io/eng-practices/review/reviewer/navigate.html),
   including how the changed code interacts with its callers.
2. [Check behavior and maintainability](https://google.github.io/eng-practices/review/reviewer/looking-for.html).
   Look for regressions, unnecessary complexity and speculative abstractions.
   Check whether tests would catch the relevant failures. Assess naming,
   comments, style and documentation for clarity and accuracy.
3. [Give respectful feedback](https://google.github.io/eng-practices/review/reviewer/comments.html)
   about the code. Explain the impact and suggest a remedy. Mark minor
   suggestions as advisory nits. Resolve disagreements using evidence,
   project conventions and engineering principles. Record the decision
   and rationale in the issue or pull request.

Follow the [review procedure](.workflow-kit/docs/workflow/review.md) for
evidence, scope, verdicts and dispositions.

<!-- workflow-kit:start -->
Follow the [Workflow Kit instructions](.workflow-kit/AGENTS.md).
<!-- workflow-kit:end -->
