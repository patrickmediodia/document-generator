# Documents Generator

Turn a Word template into a form. Upload the document, fill in its fields and
download the finished copy.

It is a web app for one person, running on their own computer. Your templates and
answers never leave it.

> [!NOTE]
> The app is being built. The `main` branch has the app shell and its API
> connection. See [what works today](#what-works-today).

## How it works

1. **Upload** a `.docx` document or a `.dotx` template.
2. **Pick** it from a gallery of cards.
3. **Fill in** a form made from the fields in the document, beside a preview.
4. **Download** the result as Word or PDF.

The app finds two kinds of field, and one document can use both.

| In Word | Example | In the form |
| --- | --- | --- |
| Content controls, from Word's Developer tab | A date picker or dropdown list | The matching input |
| Text in double braces | `{{client_name}}` | A text box |

Only templates are kept. Answers and finished documents are not saved.

## What works today

| Part | Status |
| --- | --- |
| Microsoft look, using Fluent UI | Done |
| Upload, check and store templates | [In progress](https://github.com/patrickmediodia/document-generator/issues/50) |
| Template gallery | [Planned](https://github.com/patrickmediodia/document-generator/issues/53) |
| Form and Word download | Planned |
| Run with containers | Planned |
| Preview and PDF download | Planned |

## Run locally

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and
[Node.js](https://nodejs.org/) 22.12 or later (20.19+ also works).

Start the API in one terminal. Repeat these steps to update an existing setup.

```sh
cd backend
uv python install 3.14
uv sync --locked
uv run --locked uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Start the web app in a second terminal.

```sh
cd frontend
npm ci
npm run dev
```

Open <http://localhost:5173>. The [API docs](http://127.0.0.1:8000/docs) list the
available operations.

**There is no login.** Keep both servers on this computer, and do not expose them
to a network or the internet.

## How it is built

| Folder or file | Contents |
| --- | --- |
| `frontend/` | React and TypeScript, with [Fluent UI React v9](https://storybooks.fluentui.dev/react/) |
| `backend/` | Python API, with [FastAPI](https://fastapi.tiangolo.com/) |
| `openapi.yaml` | The contract between them, which generates types for both |
| `scripts/` | Checks and tests, shared by developers and CI |
| `docs/` | Guides for contributors |

## Contribute

Every change follows [AGENTS.md](AGENTS.md) and needs the owner's approval. Read
[Workflow Kit](docs/workflow-kit.md) for how changes are planned and reviewed, and
[HTTP API changes](docs/http-api.md) before changing the API.

### Check the code

Run these from the project root before handing over a change.

```sh
./scripts/check-static.sh
./scripts/test-unit.sh
./scripts/test-browser.sh
```

[Development](docs/development.md#check-the-code) explains what each one covers and
where tests belong.

### Browser tests

The browser tests need Chromium once. Follow the
[browser setup](docs/development.md#browser-tests).

### Check one stack

To check only the frontend or backend, use the
[commands for one stack](docs/development.md#check-one-stack).
