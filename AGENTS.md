# Working on this project

Follow project instructions, conventions and host requirements. Inspect existing
work and, when resuming, check the latest handoff against the current revision.
Answer questions directly when no change is requested.

For changes, the main agent orchestrates and separate fresh workers execute
each assigned step. The orchestrator checks gates and presents decisions to
designated humans for approval. Every participant must read the
[workflow index](docs/workflow.md) and the sections it requires for their
assignment before acting.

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

## HTTP API contract

The root [OpenAPI 3.1 specification](openapi.yaml) is the authoritative API
contract for both applications. Define and review contract changes before
implementing the API, and explicitly review breaking changes and their impact
on consumers. Follow the [spec-first workflow](docs/workflow/implementation.md#http-api-changes)
for generation, integration and contract testing. Commit generated models and
types, and regenerate them from the specification whenever they need to change.

## Coding conventions

For each programming or scripting language used in the project, including
embedded scripts and new languages introduced later, document a named and
linked style guide, an aligned linter, and a formatter where available. Choose
and configure tools according to the guide and project conventions. Record
compatible tool versions or lock their dependencies, document reproducible
local check commands and run the same checks as blocking CI jobs. Set up
these standards and checks when introducing a language. Record any formatter
availability gaps and how they are covered in review.

Run required checks before handoff. Include human review of compliance with
rules the tools cannot enforce. Review any exceptions and explain targeted
suppressions. Preserve stricter project requirements and use the project's
configured tools and locked dependencies where available.

- If writing Python, follow the
  [Python conventions](docs/workflow/implementation.md#python).
- If writing Bash, follow the
  [Bash conventions](docs/workflow/implementation.md#bash).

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
and the shell conventions in the workflow. Preserve POSIX shell compatibility
for scripts using `#!/bin/sh`. ShellCheck and shfmt check tracked shell scripts
in their interpreter dialect and Bash run steps in GitHub Actions workflows.
Review shell semantics, workflow expressions and any unsupported shell or
workflow format manually. The [locked uv dependencies](backend/uv.lock)
include the shell tools and the YAML parser and type stubs.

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
  Python directive, test-scope and API contract generation checks. For Python
  alone, follow the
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

Follow the [review procedure](docs/workflow/review.md) for evidence, scope,
verdicts and dispositions.

## Reflect at ticket completion

Once per ticket, after merge and any applicable deployment verification, the
host automatically gives brief consideration to novel, actionable, reusable
lessons with a natural existing destination. Skip reflection after individual
workers, stages and retries. Remain silent if no lesson qualifies.

Batch qualifying lessons into one review. Choose the narrowest applicable
existing instruction, skill, agent definition or workflow document for each.
Include the reason, destination path and exact proposed diff, and request
explicit opt-in for each suggestion individually. An explicit "remember this"
request triggers the same review immediately. Omit lessons already proposed
for the ticket. Declined or unanswered suggestions and those without explicit
opt-in cause no persistent changes and do not block ticket completion.

Apply existing change controls to approved suggestions and use follow-up work
for closed tickets. Obtain any designated formal approvals separately.
