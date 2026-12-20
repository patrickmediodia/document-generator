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

## Check the code

From the repository root, install the locked dependencies on first use
and after either lockfile changes. Run `./scripts/check.sh` before submitting
changes.

```sh
npm ci --prefix frontend
uv sync --locked --directory backend
./scripts/check.sh
```

The script leaves source files unchanged and exits on the first failed check.
To check one language at a time, use the following commands.

- In `frontend/`, `npm run check` runs ESLint, Prettier and strict TypeScript
  checks on the app and Vite config. Follow the [Google TypeScript style
  guide](https://google.github.io/styleguide/tsguide.html). Use named exports
  for application code. Vite uses a default export for its config.
- In `backend/`, run `uv run --locked ruff check .` and
  `uv run --locked ruff format --check .`. Ruff checks naming, annotations,
  absolute imports, import order, Google docstrings and 80-column formatting
  with four-space indentation. Follow the [Google Python style
  guide](https://google.github.io/styleguide/pyguide.html).

Review names for clarity, docstrings for accuracy and API responses for
appropriate runtime validation. These require human judgment.
Run `npm run build` from `frontend/` to verify the production build separately.

For code reviews, follow [Google's review standard](https://google.github.io/eng-practices/review/reviewer/standard.html)
and the [repository review workflow](AGENTS.md#review-and-handoff).
# document-generator
# document-generator
