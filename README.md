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

This project uses [Workflow Kit v0.4.0](https://github.com/patrickmediodia/workflow-kit/releases/tag/v0.4.0)
at commit `b147e2b490ab84888e368e445827f9d5422060e9`.
Follow [AGENTS.md](AGENTS.md). Orchestrators also follow the
[workflow index](.workflow-kit/workflow/README.md), and workers follow their brief and role.
See [Manage Workflow Kit](#manage-workflow-kit) to set up a clone or change the installation.

For a Lightweight change, the orchestrator follows the
[short path](.workflow-kit/workflow/README.md#short-path-for-lightweight-changes),
with approval but no new issue, workers or independent review. For other changes,
[plan the change](.workflow-kit/workflow/planning.md) and obtain the
[initial approval](.workflow-kit/workflow/approvals.md#initial-approval) before
publishing the issue and starting implementation. Follow the
[worktree and branch convention](.workflow-kit/workflow/implementation.md#worktrees-and-branches),
the [review procedure](.workflow-kit/workflow/review.md) and the
[final approval gate](.workflow-kit/workflow/approvals.md#final-approval).

The PR template defaults to `Closes #...`. Repeat the keyword for each completed
issue when merging into the default branch, for example `Closes #12, Closes #34`.
Use `Refs #56` for partial or related work, and use only `Refs` when no issue
should close. Follow the [merge safeguards and closure checks](.workflow-kit/workflow/publication.md)
before and after merge.

Every run that dispatches a worker requires verified state publication through a
running writer, including planning, manual workers and resumed work. The writer
needs Linux and runs from a Workflow Kit v0.4.0 checkout or verified archive
outside this project. Installing the `workflow-kit` command alone does not set it
up. Start the writer and confirm it is ready before dispatching or resuming work.
Keep affected work pending if the writer or saved state is unavailable or
unconfirmed. Follow the
[v0.4.0 state publication guide](https://github.com/patrickmediodia/workflow-kit/blob/b147e2b490ab84888e368e445827f9d5422060e9/docs/monitor.md).
The terminal viewer is optional.

### Manage Workflow Kit

The `workflow-kit` command manages `.workflow-kit/`, the issue and pull request
templates in `.github/`, the worker roles in `.codex/agents/` and
`.claude/agents/`, `.claude/rules/workflow-kit.md` and the marked link in
`AGENTS.md`. Keep project rules outside these files so that upgrades and removal
stay clean.

Install or update the pinned command with uv before running it in this project.
The v0.3.0 and earlier commands cannot manage this installation.

```sh
uv tool install --reinstall --python 3.14 \
  "git+https://github.com/patrickmediodia/workflow-kit@b147e2b490ab84888e368e445827f9d5422060e9"
```

Git ignores the worker roles, so create them in each new clone and worktree.
Preview first, then apply from the project root.

```sh
workflow-kit roles
workflow-kit roles --apply
```

`workflow-kit status` tells you when to run this again, for example after a pull
or a branch switch. Do not edit the role files. See
[local roles](https://github.com/patrickmediodia/workflow-kit/blob/b147e2b490ab84888e368e445827f9d5422060e9/docs/setup/manager.md#local-roles) for worktrees, CI and
cloud sessions.

| Command | Action |
| --- | --- |
| `workflow-kit status` | Show the installed version, hosts and any local edits |
| `workflow-kit status --check` | Check for a newer release |
| `workflow-kit roles` | Preview creating or refreshing the worker roles |
| `workflow-kit upgrade` | Preview the newest release |
| `workflow-kit use --host codex claude` | Preview a change of hosts, naming every host to keep |
| `workflow-kit uninstall` | Preview removal of unchanged managed files |

Review a preview, then repeat the command with `--apply` as described in the
[setup guide](https://github.com/patrickmediodia/workflow-kit/blob/b147e2b490ab84888e368e445827f9d5422060e9/docs/setup.md#switch-releases-or-roll-back).

This command cannot return to v0.3.0 or earlier, and `workflow-kit rollback` has
no earlier selection to restore. To return to v0.3.0, revert the upgrade pull
request and reinstall the old command.

```sh
uv tool install --reinstall --python 3.14 \
  "git+https://github.com/patrickmediodia/workflow-kit@7faaf20ff628451fcc190750c46d4b558204e407"
```

In each clone or worktree where you created local roles, also delete the ignored
`.gitignore` in `.codex/agents/` and `.claude/agents/` that starts with
`# Created by workflow-kit`.

Codex and Claude Code have the same eight roles. The Claude Code roles need
version 2.1.354 or later. See the
[role guide](https://github.com/patrickmediodia/workflow-kit/blob/b147e2b490ab84888e368e445827f9d5422060e9/adapters/README.md)
to check or customize them. Claude Code loads the workflow through
`.claude/rules/workflow-kit.md`. By default, it reads the project rules in
`AGENTS.md` directly only when there is no `CLAUDE.md`, `.claude/CLAUDE.md` or
`CLAUDE.local.md` in the working directory or above. Your personal
`~/.claude/CLAUDE.md` does not count. If you add any of the first three, import
the project rules with `@AGENTS.md` in the `CLAUDE.md` beside `AGENTS.md`,
creating it if needed.

The `verify-acceptance`, `review-overview` and `review-artifact` skills are
unmanaged copies from v0.4.0, kept identical in `.agents/skills/` for Codex and
`.claude/skills/` for Claude Code. They run only when you invoke them, for
example with `$verify-acceptance` in Codex or `/verify-acceptance` in Claude
Code. Their only local change is the `.workflow-kit/` path prefix. When
changing releases, copy the matching skills to both folders by hand and reapply
that prefix.

The manager does not manage this README or the project rules in `AGENTS.md`, and
`workflow-kit status` does not report when they are out of date. After any
release change, update them by hand.

- In this README, update the version, commit, pinned links and install command.
- In `AGENTS.md`, check the opening paragraph on what the orchestrator and
  workers read against the selected release.

After uninstalling, repair or remove the remaining links to `.workflow-kit/` in
`AGENTS.md`, this README and the skills. Other clones keep their ignored role
files, so follow the
[cleanup steps](https://github.com/patrickmediodia/workflow-kit/blob/b147e2b490ab84888e368e445827f9d5422060e9/docs/setup/manager.md#local-roles). The
[MIT license](.workflow-kit/LICENSE) also covers the copied skills and the check
scripts adapted from Workflow Kit. Keep a copy of that notice if those files stay
after an uninstall.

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

## Templates

The API keeps Word templates and the fields found in them. See
[openapi.yaml](openapi.yaml) for the operations. It has no login, so it accepts
requests only for `localhost`, `127.0.0.1` or `[::1]`, and refuses uploads and
deletions from other websites. Keep the server bound to `127.0.0.1`.

### Data directory

Templates, including the uploaded files, are stored in `templates.sqlite3` in
`backend/data`, which Git ignores. Set `DOCGEN_DATA_DIR` to use another
directory. A relative path starts from the directory the server is started in.
The server creates the directory, and does not start if it cannot write to it or
if a newer version of the app wrote the data.

To remove every template, stop the server and delete the data directory. A
single template can be deleted through the API. The uploaded file name appears
in the server's local access log.

### Accepted files and limits

Upload a `.docx` or `.dotx` file as the request body, with its Word content type
and the file name in the `filename` parameter. For example, with the server
running:

```sh
curl --data-binary @letter.docx \
  -H 'Content-Type: application/vnd.openxmlformats-officedocument.wordprocessingml.document' \
  'http://127.0.0.1:8000/api/templates?filename=letter.docx'
```

Fields come from text, date, dropdown, combo box and checkbox content controls,
and from `{{name}}` text. A document needs at least one. The response's
`notices` list what was left out, such as locked or unsupported controls.

| Limit | Value |
| --- | --- |
| Uploaded file | 10 MB |
| Entries in the package | 2,000 |
| Expanded size | 100 MB |
| XML in all parts together, expanded | 20 MB |
| One run of XML text, and XML nesting | 10 million bytes, 256 levels |
| Fields | 500 |

These files are refused.

- Anything that is not a `.docx` or `.dotx`, including older `.doc` files,
  password-protected files and Strict Open XML.
- Damaged files.
- Files with macros.
- Files with a document type declaration, embedded OLE or ActiveX objects,
  imported file chunks, external links other than hyperlinks and the attached
  template, or field codes that fetch or run outside content. Charts with an
  ordinary embedded workbook are accepted.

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

The gate adopts the [Workflow Kit v0.4.0 contributor checks](https://github.com/patrickmediodia/workflow-kit/blob/b147e2b490ab84888e368e445827f9d5422060e9/docs/contributing.md#development-checks)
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
