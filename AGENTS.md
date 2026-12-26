# Working on this project

Every change follows the [Workflow Kit instructions](.workflow-kit/AGENTS.md)
and needs human approval. The main agent orchestrates and reads them before
starting or resuming work. It makes Lightweight changes itself, without workers
or independent review, does publication steps and gives other work to fresh
workers. Workers follow their brief and role, these project instructions and
the guides their brief or role names.

## HTTP API contract

The root [OpenAPI 3.1 specification](openapi.yaml) is the authoritative API
contract for both applications. Define and review contract changes before
implementing the API, and explicitly review breaking changes and their impact
on consumers. Follow the [spec-first workflow](docs/http-api.md) for
generation, integration and contract testing. Commit generated models and
types, and regenerate them from the specification whenever they need to change.

## Coding conventions

Give each file one job, and say it in its first line. Keep a constant beside its
only reader.

### Frontend

- Follow Google's TypeScript conventions when editing `.ts` or `.tsx` files. Use
  two-space indentation, single quotes, semicolons, and named exports for
  application code. [Google TypeScript Style Guide](https://google.github.io/styleguide/tsguide.html)
- Keep TypeScript strict, including `noUncheckedIndexedAccess` and
  `exactOptionalPropertyTypes`. Treat unvalidated API data as `unknown` and narrow it
  before use. Use `import type` for imports used only as types.
- Use [Fluent UI React v9](https://storybooks.fluentui.dev/react/) for UI
  components. Import them from `@fluentui/react-components`, and icons from
  `@fluentui/react-icons`. Style with `makeStyles`, `mergeClasses` and `tokens`,
  not hard-coded colors or theme CSS variables. Keep one `FluentProvider` at the
  application root. Do not add another component library or CSS framework, or a
  Fluent `-preview` or `-compat` package, without an approved plan.
- ESLint and Knip enforce these conventions, the import rules between folders, and
  unused code. The rules are in `frontend/eslint/`, applied by
  `frontend/eslint.config.js` and `tests/e2e/eslint.config.js`. Fix the code rather
  than disabling a rule. If a rule is wrong for a line, disable only that rule on
  that line and give the reason after `--`. If it is wrong for correct code in
  general, propose a configuration change. When you add a group of rules, add a
  planted fault to `frontend/src/eslint-*.test.ts`. Lint cannot see what
  Fluent components render, so also check names, focus and keyboard use in the
  browser.

### Backend

- Routers declare operations and call code elsewhere.
- Follow Google's Python conventions when editing `.py` files. Use four-space
  indentation, type annotations and Google-style docstrings. Review changes
  against the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html).
  The [Pylint plugin](scripts/pylint_plugins/README.md)
  flags direct imports of resolved nonmodule symbols. Review unresolved
  imports, alias choices and typing exemptions even when lint passes.
- Treat unvalidated JSON as `object` and check its shape and values before use.
  Even with [strict mypy](backend/pyproject.toml) (`disallow_any_explicit`,
  `ignore-without-code`), `response.json()` can still yield an inferred `Any`.

### Lean

- Follow the [Mathlib style](https://mathlib.org/contribute/style.html) in
  `tests/proofs/`: 100 columns and two-space proofs. Lean has no official formatter, so
  review covers layout.
- Lean's own linters run in the build, and a warning is an error. Every
  definition needs a description.
- Each file starts with its job in plain words. No proof uses `sorry` or an added
  axiom. Use no library beyond Lean itself.
- CI runs `./scripts/check-proofs.sh`. With Lean installed, also run it yourself for
  changes to `tests/proofs/` or to the field rules. See [Verification](docs/verification.md).

### Development tooling

Frontend checks use ESLint, Knip, Prettier and strict TypeScript with the
locked npm dependencies of [the page](frontend/package-lock.json) and
[the browser tests](tests/e2e/package-lock.json). Python checks use Ruff,
Pylint and strict mypy with the [locked uv dependencies](backend/uv.lock).
Limit nesting and document actual returns and raised exceptions. The separate
Ruff preview lint pass checks these rules (`PLR1702`, `DOC201`, `DOC501`).
Do not use `noqa` directives in Python source or stubs.

Follow the [Google Shell Style Guide](https://google.github.io/styleguide/shellguide.html)
and the [shell conventions](.workflow-kit/workflow/implementation.md#bash)
in the workflow. Preserve POSIX shell compatibility for scripts using
`#!/bin/sh`. ShellCheck and shfmt check tracked shell scripts
in their interpreter dialect and Bash run steps in GitHub Actions workflows.
Review shell semantics, workflow expressions and any unsupported shell or
workflow format manually. The [locked uv dependencies](backend/uv.lock)
include the shell tools and the YAML parser and type stubs.

Stage new files before running checks that use Git's tracked file list.
Keep tests in the [documented discovery scopes](docs/development.md#check-the-code) so
the same local and CI jobs run them. Review runner discovery and exclusions
when adding suites or changing test configuration.

## Project implementation and checks

Use test-driven development (TDD) for new behavior and bug fixes. Write one
test through a public interface and confirm it fails for the expected reason.
Make the smallest change that passes the test, then refactor with tests green.
Repeat for each behavior. Keep tests deterministic and independent. Record
the failing and passing results in the issue or explain any exception there.

CI runs everything it can. Run on your own computer what CI cannot, and what
tells you early that a change works. Don't repeat a full suite that CI runs.

**Before handoff**, run these from the repository root:

- `./scripts/check-static.sh`. For Python alone, use the
  [checks for one stack](docs/development.md#check-one-stack).
- The tests of the code that you changed, and of the code that uses it. For a
  change to the page, that includes its browser tests in Chromium. See the
  [browser setup](docs/development.md#browser-tests).

**In CI**, every pull request runs all the static checks, the unit, browser,
container and converter tests, the proofs and the dependency check. When one
fails, reproduce it with that job's script, fix it and record the seed of a
browser failure.

**Only on a computer**, when the change needs it and you have the means:

- Podman, because CI uses Docker.
- Speed and memory, with numbers before and after.
- Microsoft Word, Google Docs, Safari, a phone and a screen reader.

Rerun affected checks after edits. In the pull request, record the commands,
results and revision. Write "CI" for what you leave to it and "not tried" for
what nobody ran, never "pass" for a check that you did not see pass. Don't merge
while a check in CI fails or has not run on the final revision.

When a change affects something people can see, show it working in the pull
request with screenshots or video of the app at the reviewed commit. For other
changes in behavior, show the request and response or the command output as text.
Follow the `pr-media` skill when planning, capturing and attaching this evidence,
in [Claude Code](.claude/skills/pr-media/SKILL.md) or
[Codex](.agents/skills/pr-media/SKILL.md). Only the orchestrator, or a publisher it
dispatches, attaches media.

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
   comments, style and documentation for clarity and accuracy. State the job of
   each new or heavily changed file in one sentence. A file with several jobs
   must be split before approval.
3. [Give respectful feedback](https://google.github.io/eng-practices/review/reviewer/comments.html)
   about the code. Explain the impact and suggest a remedy. Mark minor
   suggestions as advisory nits. Resolve disagreements using evidence,
   project conventions and engineering principles. Record the decision
   and rationale in the issue or pull request.

Follow the [review procedure](.workflow-kit/workflow/review.md) for
evidence, scope, verdicts and dispositions.

<!-- workflow-kit:start -->
Follow the [Workflow Kit instructions](.workflow-kit/AGENTS.md).
<!-- workflow-kit:end -->
