# Documents Generator

## Run locally

Install Node.js 20 LTS (20.19 or later) or Node.js 22.12 or later.
Install Python 3.11 or later and uv.

Start FastAPI in one terminal.

```sh
cd backend
uv sync --locked
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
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
and after either lockfile changes. Run `./scripts/check.sh` before submitting
changes.

```sh
npm ci --prefix frontend
uv sync --locked --directory backend
./scripts/check.sh
```

The script runs static checks and both test suites. It leaves source files
unchanged and exits on the first failed check.

### Run tests only

Each command runs once and exits. The suites run without a live server
and leave the Vite proxy untested.

| Directory | Command | Coverage |
| --- | --- | --- |
| `frontend/` | `npm test` | Vitest and React Testing Library simulate HTTP requests and check the pending, connected and unavailable states. |
| `backend/` | `uv run --locked python -m pytest` | FastAPI's TestClient checks the status code and JSON for `GET /api/health` in process. |

### Check one stack

- In `frontend/`, `npm run check` runs ESLint, Prettier, strict TypeScript
  checks and Vitest. Follow the [Google TypeScript style
  guide](https://google.github.io/styleguide/tsguide.html). Use named exports
  for application code. Vite uses a default export for its config.
- In `backend/`, run `uv run --locked ruff check .` and
  `uv run --locked ruff format --check .`, then run pytest as shown above.
  Ruff checks naming, annotations, absolute imports, import order, Google
  docstrings and 80-column formatting with four-space indentation.
  Follow the [Google Python style
  guide](https://google.github.io/styleguide/pyguide.html).

Review names for clarity, docstrings for accuracy and API responses for
appropriate runtime validation. These require human judgment.
Run `npm run build` from `frontend/` to verify the production build separately.

For code reviews, follow [Google's review standard](https://google.github.io/eng-practices/review/reviewer/standard.html)
and the [repository review workflow](AGENTS.md#review-and-handoff).
# document-generator
# document-generator
