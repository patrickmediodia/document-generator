# Documents Generator

## Run locally

Install Node.js 20 LTS (20.19 or later) or Node.js 22.12 or later.
Install Python 3.11 or later and uv.

Start FastAPI in one terminal.

```sh
cd backend
uv sync
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Start React in a second terminal.

```sh
cd frontend
npm install
npm run dev
```

Open [the frontend](http://localhost:5173). It shows the connection status
for `/api/health`, which Vite proxies to FastAPI on port 8000. Open
[the API docs](http://127.0.0.1:8000/docs) to inspect the endpoint.

## Check the code

Run `npm run build` from `frontend/` to type-check and build the React app.
Run `uv run ruff check .` and `uv run ruff format --check .` from `backend/`.

The source follows the Google style guides.
[TypeScript guide](https://google.github.io/styleguide/tsguide.html)
[Python guide](https://google.github.io/styleguide/pyguide.html)
# document-generator
# document-generator
