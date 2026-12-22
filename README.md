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

This project uses [Workflow Kit v0.1.0](https://github.com/patrickmediodia/workflow-kit/releases/tag/v0.1.0)
at commit `f538e6b30630b067451dde3d5a1d9f859af14c6c`.
Follow [AGENTS.md](AGENTS.md) and the [workflow index](docs/workflow.md).

[Plan the change](docs/workflow/planning.md) and obtain the
[initial approval](docs/workflow/approvals.md#initial-approval) before
publishing the issue and starting implementation. Follow the
[worktree and branch convention](docs/workflow/implementation.md#worktrees-and-branches),
the [review procedure](docs/workflow/review.md) and the
[final approval gate](docs/workflow/approvals.md#final-approval).

The PR template defaults to `Closes #...`. Repeat the keyword for each completed
issue when merging into the default branch, for example `Closes #12, Closes #34`.
Use `Refs #56` for partial or related work, and use only `Refs` when no issue
should close. Follow the [merge safeguards and closure checks](docs/workflow/publication.md)
before and after merge.

## Check the code

Run these scripts from the repository root. Repeat `npm ci` in `frontend/`
or `uv sync --locked` in `backend/` when the corresponding lockfile changes.

| Command | Coverage | When to run |
| --- | --- | --- |
| `./scripts/check-static.sh` | ESLint, Prettier, strict TypeScript, Ruff, strict mypy and Pylint | Before every handoff |
| `./scripts/test-unit.sh` | Vitest and pytest | Before every handoff |
| `./scripts/test-browser.sh` | Playwright with Chromium, Vite and FastAPI | For browser, API integration or browser test changes |

Keep Vitest tests (`*.test.ts`, `*.test.tsx`) beside the source in
`frontend/src/` and Playwright specs (`*.spec.ts`) in `frontend/tests/e2e/`.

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

In `backend/`, check FastAPI, the [Pylint plugin](scripts/pylint_plugins/README.md)
and their tests.

```sh
uv run --locked ruff check --config pyproject.toml . ../scripts/pylint_plugins
uv run --locked ruff format --config pyproject.toml --check . ../scripts/pylint_plugins
uv run --locked mypy app tests ../scripts/pylint_plugins
PYTHONPATH="$PWD/../scripts" uv run --locked pylint \
  --load-plugins=pylint_plugins app tests ../scripts/pylint_plugins
uv run --locked python -m pytest tests ../scripts/pylint_plugins/tests
```

[Our mypy settings](backend/pyproject.toml) reject explicit `Any` (`disallow_any_explicit`)
and bare ignores (`ignore-without-code`). Strict mypy can still infer `Any` from
`response.json()`. Treat JSON as `object` and validate it before use.
Review [unresolved imports, aliases and typing exemptions](AGENTS.md#backend) manually.
