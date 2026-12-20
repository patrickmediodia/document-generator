# Documents Generator

## Run locally

Install Node.js 20 LTS (20.19 or later) or Node.js 22.12 or later.
Install uv to manage Python and backend dependencies. The backend requires
Python 3.14.x. The pin in `backend/.python-version` allows patch updates.

Set up the backend and start FastAPI in one terminal. Run the same setup
when migrating an existing checkout from an older Python version.

```sh
cd backend
uv python install 3.14
uv sync --locked
uv run --locked python --version
uv run --locked uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Start React in a second terminal.

```sh
cd frontend
npm ci
npm run dev
```

Open [the frontend](http://localhost:5173). It shows the connection status
for `/api/health`, which Vite proxies to FastAPI on port 8000. Open
[the API docs](http://127.0.0.1:8000/docs) to inspect the endpoint.

## Plan a change

Before implementation, record the [plan](AGENTS.md#plan) in the remote GitHub
issue. For every agreed change to the plan, scope, user stories or acceptance
criteria, even a minor edit, obtain explicit human approval to publish it.
Update the existing issue and confirm the update before continuing. If approval
is missing or the update fails or cannot be confirmed, pause work and report
the blocker. A local draft or pull request alone is insufficient. In projects
without GitHub, record the plan and its updates in the existing work record
before proceeding.

Name issue branches `<issue-id>-<issue-slug>` with an unpadded numeric issue ID,
a lowercase kebab-case slug and no provider prefix. For example, use
`12-document-cli-help`. Invalid names include `012-document-cli-help`,
`12-Document-Cli-Help`, `12-document_cli_help` and `codex/12-document-cli-help`.

## Check the code

From the repository root, install the locked dependencies on first use
and after either lockfile changes.

```sh
npm ci --prefix frontend
uv sync --locked --directory backend
```

Each script runs independently and exits with a nonzero status on failure.
Replace calls to the former `./scripts/check.sh` with the first two commands.

| Command | Coverage | When to run |
| --- | --- | --- |
| `./scripts/check-static.sh` | ESLint, Prettier, strict TypeScript, Ruff lint and format checks, strict mypy and Pylint | Before every handoff |
| `./scripts/test-unit.sh` | Vitest and pytest | Before every handoff |
| `./scripts/test-browser.sh` | Playwright Chromium through Vite and FastAPI | For changes affecting the browser, API integration or browser tests |

Static and unit checks require no browsers or running servers.

Place Vitest unit tests (`*.test.ts`) and component tests (`*.test.tsx`)
alongside the code they cover in `frontend/src/`. Put Playwright end-to-end
tests in `frontend/tests/e2e/` and name them `*.spec.ts`.

### Browser tests

Install Chromium and the video recorder on first use and after Playwright
upgrades. Run these commands from the repository root.

```sh
(cd frontend && npx playwright install chromium --only-shell)
./scripts/test-browser.sh
```

Playwright starts FastAPI on `127.0.0.1:18000` and Vite on `127.0.0.1:15173`
and stops them on exit. Keep both ports free. If either is occupied, the
command fails without reusing the existing server.

The smoke tests load the page at desktop and mobile viewport sizes, check
the real health response through Vite and verify the connected message.
Three seeded cases vary viewport dimensions and simulate a network failure,
a server error and an invalid response. Each checks the unavailable message,
removes the simulation and reloads against FastAPI to verify recovery.

The default seed is `42`. Replay a failure with the seed in the test title
or choose a different seed to exercise other cases.

```sh
BROWSER_SEED=42 ./scripts/test-browser.sh
```

Failed browser assertions retain a PNG screenshot, WebM video and `trace.zip`
under `frontend/test-results/`. Open the screenshot and video locally. From
`frontend/`, run `npx playwright show-trace test-results/<case>/trace.zip`
with the reported trace path. Copy evidence you need before rerunning because
Playwright clears the output directory on the next run.

### Check one stack

| Directory | Command | Coverage |
| --- | --- | --- |
| `frontend/` | `npm test` | Vitest and React Testing Library simulate HTTP requests and check the pending, connected and unavailable states. |
| `backend/` | `uv run --locked python -m pytest tests ../scripts/pylint_plugins/tests` | Check the status and JSON for `GET /api/health` and exercise the Pylint plugin through its CLI. |

- In `frontend/`, `npm run check` runs ESLint, Prettier and strict TypeScript
  checks. Follow the [Google TypeScript style
  guide](https://google.github.io/styleguide/tsguide.html). Use named exports
  for application code. Vite and Playwright use default exports for config.
- In `backend/`, run the following static checks before pytest.

```sh
uv run --locked ruff check --config pyproject.toml . ../scripts/pylint_plugins
uv run --locked ruff format --config pyproject.toml --check . ../scripts/pylint_plugins
uv run --locked mypy app tests ../scripts/pylint_plugins
PYTHONPATH="$PWD/../scripts" uv run --locked pylint \
  --load-plugins=pylint_plugins app tests ../scripts/pylint_plugins
```

Strict mypy covers FastAPI, the Pylint plugin and their tests. We also enable
`disallow_any_explicit` to reject explicit `Any` and `ignore-without-code`
to reject bare `# type: ignore` comments. Library calls such as
`response.json()` can still return an inferred `Any`. Start with
`payload: object = response.json()` and validate the shape and values
before use. The [health test](backend/tests/test_health.py) compares the
entire payload with the expected dictionary.

Ruff checks naming, annotations, imports, Google docstrings and 80-column
formatting with four-space indentation. Pylint uses [Google's configuration](backend/pylintrc)
and a [portable plugin](scripts/pylint_plugins/README.md) that flags direct
symbol imports such as `from math import sqrt`. Use `import math` and call
`math.sqrt(4)`. Check unresolved imports, aliases and typing exemptions
against [Google's import rules](https://google.github.io/styleguide/pyguide.html#22-imports).

Review names for clarity, docstrings for accuracy and API responses for
appropriate runtime validation. These require human judgment.
Run `npm run build` from `frontend/` to verify the production build separately.

For code reviews, follow [Google's review standard](https://google.github.io/eng-practices/review/reviewer/standard.html)
and the [repository review workflow](AGENTS.md#review-and-handoff).
# document-generator
# document-generator
