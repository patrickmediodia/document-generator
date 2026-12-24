# Documents Generator

## Run locally

Install Node.js 20 (20.19+) or 22.12+ and uv. Start FastAPI with Python 3.14.x
in one terminal. The same setup upgrades an existing backend environment.

```sh
cd backend
uv python install 3.14
uv sync --locked
uv run --locked uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Start React in a second terminal.

```sh
cd frontend
npm ci
npm run dev
```

Open the [frontend](http://localhost:5173) to check the connection to
FastAPI or inspect `GET /api/health` in the [API docs](http://127.0.0.1:8000/docs).

## Plan a change

This project uses [Workflow Kit v0.3.0](https://github.com/patrickmediodia/workflow-kit/releases/tag/v0.3.0)
at commit `7faaf20ff628451fcc190750c46d4b558204e407`.
Follow [AGENTS.md](AGENTS.md). Orchestrators also follow the
[workflow index](.workflow-kit/docs/workflow.md), and workers follow their brief and role.
See [Manage Workflow Kit](#manage-workflow-kit) to check or change the installation.

[Plan the change](.workflow-kit/docs/workflow/planning.md) and obtain the
[initial approval](.workflow-kit/docs/workflow/approvals.md#initial-approval) before
publishing the issue and starting implementation. Follow the
[worktree and branch convention](.workflow-kit/docs/workflow/implementation.md#worktrees-and-branches),
the [review procedure](.workflow-kit/docs/workflow/review.md) and the
[final approval gate](.workflow-kit/docs/workflow/approvals.md#final-approval).

The PR template defaults to `Closes #...`. Repeat the keyword for each completed
issue when merging into the default branch, for example `Closes #12, Closes #34`.
Use `Refs #56` for partial or related work, and use only `Refs` when no issue
should close. Follow the [merge safeguards and closure checks](.workflow-kit/docs/workflow/publication.md)
before and after merge.

Every orchestrated run requires verified state publication through a running
writer, including planning, manual workers and resumed work. The writer needs
Linux and runs from a Workflow Kit v0.3.0 checkout or verified archive outside
this project. Installing the `workflow-kit` command alone does not set it up.
Start the writer and confirm it is ready before dispatching or resuming work.
Keep affected work pending if the writer or saved state is unavailable or
unconfirmed. Follow the
[v0.3.0 state publication guide](https://github.com/patrickmediodia/workflow-kit/blob/7faaf20ff628451fcc190750c46d4b558204e407/docs/monitor.md).
The terminal viewer is optional.

### Manage Workflow Kit

The `workflow-kit` command manages `.workflow-kit/`, the issue and pull request
templates in `.github/`, the worker roles in `.codex/agents/` and
`.claude/agents/`, and the marked link in `AGENTS.md`. Keep project rules outside
these files so that upgrades and removal stay clean.

Install or update the pinned command with uv before running it in this project.
The v0.2.0 command cannot read this installation.

```sh
uv tool install --reinstall --python 3.14 \
  "git+https://github.com/patrickmediodia/workflow-kit@7faaf20ff628451fcc190750c46d4b558204e407"
```

| Command | Action |
| --- | --- |
| `workflow-kit status` | Show the installed version, hosts and any local edits |
| `workflow-kit status --check` | Check for a newer release |
| `workflow-kit upgrade` | Preview the newest release |
| `workflow-kit use --host codex claude` | Preview a change of hosts, naming every host to keep |
| `workflow-kit use v0.2.0 --host none` | Preview a return to v0.2.0 without roles |
| `workflow-kit uninstall` | Preview removal of unchanged managed files |

Review a preview, then repeat the command with `--apply` as described in the
[setup guide](https://github.com/patrickmediodia/workflow-kit/blob/7faaf20ff628451fcc190750c46d4b558204e407/docs/setup.md#switch-releases-or-roll-back).
`workflow-kit rollback` cannot restore v0.2.0 because this command cannot
install that release's roles. To return to the previously copied files, revert
the migration pull request.

Codex and Claude Code have the same eight roles. The Claude Code roles need
version 2.1.354 or later. See the
[role guide](https://github.com/patrickmediodia/workflow-kit/blob/7faaf20ff628451fcc190750c46d4b558204e407/adapters/README.md)
to check or customize them. By default, Claude Code reads `AGENTS.md` directly
only when there is no `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` in
the working directory or above. Your personal `~/.claude/CLAUDE.md` does not
count. If you add any of the first three, import the project rules with
`@AGENTS.md` in the `CLAUDE.md` beside `AGENTS.md`, creating it if needed.

The `verify-acceptance`, `review-overview` and `review-artifact` skills are
unmanaged copies from v0.3.0, kept identical in `.agents/skills/` for Codex and
`.claude/skills/` for Claude Code. They run only when you invoke them, for
example with `$verify-acceptance` in Codex or `/verify-acceptance` in Claude
Code. Their only local change is the `.workflow-kit/docs/` path prefix. When
changing releases, copy the matching skills to both folders by hand and reapply
that prefix.

The manager does not manage this README or the project rules in `AGENTS.md`, and
`workflow-kit status` does not report when they are out of date. After any
release change, including a return to v0.2.0 with
`workflow-kit use v0.2.0 --host none`, update them by hand.

- In this README, update the version, commit and pinned links. When upgrading,
  also update the install command. After a return to v0.2.0, keep the v0.3.0
  command, because the v0.2.0 command cannot read an installation that had Claude
  Code roles just before.
- In `AGENTS.md`, check the opening paragraph on what the orchestrator and
  workers read against the selected release.

After uninstalling, repair or remove the remaining links to `.workflow-kit/` in
`AGENTS.md`, this README and the skills. The [MIT license](.workflow-kit/LICENSE)
also covers the copied skills and the check scripts adapted from Workflow Kit.
Keep a copy of that notice if those files stay after an uninstall.

## API contract

The root [openapi.yaml](openapi.yaml) defines the HTTP API using OpenAPI 3.1.
Follow the [spec-first implementation workflow](docs/http-api.md)
for contract review before implementation and explicit review of breaking
changes. FastAPI generates its own `/openapi.json` from the implemented routes
and models. Tests compare that document structurally with the specification
and exercise the actual API and its consumers.

Install the locked backend and frontend dependencies as described in
[Run locally](#run-locally), then run this command from the repository root.

```sh
uv run --project backend --locked python scripts/ci/generate_api.py
```

The command validates the contract through Redocly's integration in
[openapi-typescript](https://openapi-ts.dev/), generates
[Pydantic v2 models](backend/app/api_models.py) using
[datamodel-code-generator](https://pypi.org/project/datamodel-code-generator/),
and generates [TypeScript types](frontend/src/api-types.ts). It formats both
outputs with the project's locked formatters. Commit both generated files
with contract changes. The following command checks for invalid specifications
and missing or stale outputs without rewriting tracked files.

```sh
uv run --project backend --locked python scripts/ci/generate_api.py --check
```

The same check runs in `./scripts/check-static.sh` locally and in CI. Keep the
backend route and frontend validation aligned with the generated types and
retain runtime checks for unvalidated JSON.

### Health schema migration

`GET /api/health` still returns HTTP 200 with `application/json` and exactly
`{"status":"ok"}`. The previous published response schema permitted an empty
map with optional arbitrary string keys whose values were `"ok"`. The new
`HealthResponse` schema requires `status` with literal value `"ok"`.
Regenerated clients may need to replace map-shaped types and fixtures lacking
`status` with the named response shape. The operation ID
`health_api_health_get` remains the same. There is no data migration. Revert
the contract, generated definitions, integration, tooling and documentation
together if a rollback is required.

## Check the code

Run these scripts from the repository root. Repeat `npm ci` in `frontend/`
or `uv sync --locked` in `backend/` when the corresponding lockfile changes.

| Command | Coverage | When to run |
| --- | --- | --- |
| `./scripts/check-static.sh` | ESLint, Prettier, strict TypeScript, Ruff (including targeted preview rules), strict mypy, Pylint, ShellCheck, shfmt, Python directive, test-scope and API contract generation checks | Before every handoff |
| `./scripts/test-unit.sh` | Vitest and pytest, including checker regression tests | Before every handoff |
| `./scripts/test-browser.sh` | Playwright with Chromium, Vite and FastAPI | For browser, API integration or browser test changes |

The CI workflow runs the same three scripts with locked dependencies. Stage
new files before running the static checks because the shell, Python directive
and test-scope checks use the Git-tracked file list.

Keep Vitest tests (`*.test.ts`, `*.test.tsx`) beside the source in
`frontend/src/` and Playwright specs (`*.spec.ts`) in `frontend/tests/e2e/`.
Keep pytest test files in `backend/tests/`, `scripts/pylint_plugins/tests/`
or `scripts/ci/tests/`. Use pytest's `test_*.py` or `*_test.py` naming.
The test-scope guard rejects recognized test filenames outside these suite
directories or inside their default excluded directories and config files.
Check actual test collection when changing runner settings or
adding new suites and keep this guard aligned with those changes.

The gate adopts the [Workflow Kit v0.3.0 contributor checks](https://github.com/patrickmediodia/workflow-kit/blob/7faaf20ff628451fcc190750c46d4b558204e407/docs/contributing.md#development-checks)
for ShellCheck, shfmt, prohibited Python `noqa` directives and selected Ruff
preview rules. The shell checker lints and compares formatting without
running the scripts or workflow snippets. It checks tracked shell files and
Bash run steps in tracked GitHub Actions workflows. Follow the
[project coding conventions](AGENTS.md#development-tooling) for manual review.
ShellCheck, shfmt, PyYAML and its typing stubs are development dependencies
pinned in `backend/uv.lock`.

### Browser tests

Keep ports `18000` and `15173` free for FastAPI and Vite. Install Chromium
on first use and after Playwright upgrades.

```sh
(cd frontend && npx playwright install chromium --only-shell)
./scripts/test-browser.sh
```

Replay failures with the seed from the test title, for example
`BROWSER_SEED=42 ./scripts/test-browser.sh` (default seed `42`).

Copy screenshots, videos and traces from `frontend/test-results/` before
rerunning. To view a trace, run `npx playwright show-trace test-results/<case>/trace.zip`
from `frontend/` with the reported path.

### Check one stack

In `frontend/`, run `npm run check` and `npm test`. Use `npm run build` for
the production build.

From the repository root, run the repository-wide development checks
individually.

```sh
uv run --project backend --locked python scripts/ci/check_noqa.py
uv run --project backend --locked python scripts/ci/check_test_scopes.py
uv run --project backend --locked python scripts/ci/check_shell.py
uv run --project backend --locked python scripts/ci/generate_api.py --check
```

In `backend/`, check FastAPI, the [Pylint plugin](scripts/pylint_plugins/README.md),
the repository checkers and their tests. Install the frontend dependencies as
well because the API generation checker tests use both generators.

```sh
plugins=../scripts/pylint_plugins
checkers=../scripts/ci
uv run --locked ruff check --config pyproject.toml . "$plugins" "$checkers"
uv run --locked ruff format --config pyproject.toml --check . "$plugins" "$checkers"
uv run --locked ruff check --config pyproject.toml --config lint.preview=true \
  --select PLR1702,DOC201,DOC501 . "$plugins" "$checkers"
uv run --locked mypy app tests "$plugins" "$checkers"
PYTHONPATH="$PWD/../scripts" uv run --locked pylint \
  --load-plugins=pylint_plugins app tests "$plugins" "$checkers"
uv run --locked python -m pytest tests ../scripts/pylint_plugins/tests ../scripts/ci/tests
```

[Our mypy settings](backend/pyproject.toml) reject explicit `Any` (`disallow_any_explicit`)
and bare ignores (`ignore-without-code`). Strict mypy can still infer `Any` from
`response.json()`. Treat JSON as `object` and validate it before use.
Review [unresolved imports, aliases and typing exemptions](AGENTS.md#backend) manually.
