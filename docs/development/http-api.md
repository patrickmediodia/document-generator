# HTTP API changes

Start with [openapi.yaml](../../openapi.yaml), using the
[OpenAPI 3.1 standard](https://spec.openapis.org/oas/v3.1.0.html). Review the
contract diff before implementing API changes. Identify changed operations,
request and response shapes, status codes and media types. Explicitly review
breaking changes with their affected consumers, migration and rollback plans.
Use the existing planning, risk and approval gates for any change in mandate.

Regenerate the committed Pydantic models, and the page's types, client,
queries and answer checks, using the [documented command](#generate-the-client-and-models). Keep
references within the contract file. Generated files must be reproduced by the
locked tools, so make changes through the specification or generation tooling,
and never edit them. Keep route handlers in handwritten code, using the
generated definitions at the API boundary. Treat incoming JSON as unvalidated
data: the page checks answers with the generated checks, and the backend checks
requests with its models. The page's requests, queries and changes are
defined as the [development guide](getting-started.md) says.

Add or update public-interface tests for the approved contract, applying TDD
for new behavior. Compare FastAPI's independently generated `/openapi.json`
structurally with the specification, check registered operations, and exercise actual
HTTP responses and consumer behavior, including relevant failure cases. Run
the static generation check and the affected tests before handoff. CI runs every
suite.

## Generate the client and models

Install the locked backend and frontend dependencies as described in
[Run from source](getting-started.md#run-from-source), then run this command from the repository root.

```sh
uv run --project backend --locked python scripts/ci/generate_api.py
```

The command validates the contract with
[Redocly](https://redocly.com/docs/cli/), generates
[Pydantic v2 models](../../backend/api/app/api_models.py) using
[datamodel-code-generator](https://pypi.org/project/datamodel-code-generator/),
and writes the page's [types, client, queries and answer checks](../../frontend/src/api)
with [Hey API](https://heyapi.dev/), as
[its settings](../../frontend/openapi/openapi-ts.config.ts) say. It formats the outputs
with the project's locked formatters. Commit them with contract changes.
Keep backend routes aligned with the generated models.

This command checks for invalid specifications and missing, stale or left-over
outputs without rewriting tracked files.

```sh
uv run --project backend --locked python scripts/ci/generate_api.py --check
```

The same check runs in `./scripts/check-static.sh` locally and in CI. The page
accepts codes that it does not know.

## Previewing a blank template

For a signed-in gallery preview, send `{"answers":{}}` to
`POST /api/templates/{template_id}/preview` with the original account header.
Keep the PDF in memory. It includes static template text and leaves every
field blank. Each attempt uses one conversion and shares the two signed-in
output slots with downloads. The local gallery continues to use `/pdfs`.

## Receiving a generated file

With sign-in off, read the binary Word or PDF response directly. With
sign-in on, use the generated client to read the POST as a stream.
Follow the [response contract](../../openapi.yaml) for both formats.

1. On `ready`, keep the response open. Verify the original account again.
2. Within 15 seconds of readiness, navigate a same-origin iframe to the
   attachment using the supplied ID. Only the browser's native navigation
   can provide the required request metadata. The original live session
   must claim the file. Another login for the same person cannot claim it.
3. Treat `released` as confirmation of authorization only. The browser can
   still block or cancel the save. On `expired`, interruption or uncertainty,
   check browser downloads before a manual retry. Never replay a submission
   automatically.

Keep IDs and file URLs out of logs. [Check the proxy](../security/authentication.md#check-signed-in-downloads)
before deploying a matched API and page.

## Page addresses

Start each new API path with `/api/`. With a built frontend, FastAPI gives
the app's `index.html` for HTML requests to page addresses such as
`/templates/ID` and `/recycle-bin`. The app shows “Page not found” for an
unknown page. The fallback excludes `/api`, `/assets` and everything under
them. Missing files there return 404 with `Cache-Control: no-store`. A client
that does not ask for HTML still gets 404 for an unknown page.

## Backend layout

The backend follows FastAPI's
[bigger applications](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
guide, with absolute imports.

| Path in `backend/api/app/` | Holds |
| --- | --- |
| `main.py` | `create_app`, which registers the handlers and routers |
| `config.py` | Settings read from the environment |
| `errors.py` | The errors that one part raises for another |
| `api_models.py` | Models generated from the specification |
| `routers/` | One module-level `APIRouter` for each group of operations |
| `routers/error_responses.py` | Describing the error answers of operations |
| `backup/` | The command that saves, checks and restores the library |
| `web/` | What surrounds every request |
| `web/dependencies.py` | What operations receive, as `Annotated` aliases |
| `web/exception_handlers.py` | Errors turned into the contract's error body |
| `web/local_source.py` | Refusing requests from other hosts and websites |
| `authentication/downloads.py` | Limiting live outputs and assigning each file to one transfer |
| `web/delivery.py` | Sending a generated file locally or reporting signed-in status |
| `web/preview.py` | Holding a preview slot and checking the session at release |
| `web/attachment.py` | Claiming and sending a file to the authenticated browser |
| `web/request_guard.py` | Refusing a document request before its body is parsed |
| `web/early_answers.py` | Answering before a body has arrived, then taking in the rest |
| `processing/` | Giving work its turn, and running the programs that do it |
| `processing/uploads.py` | Reading a request's body within its limits |
| `processing/work_queue.py` | Giving work its place and turn, first come, first served |
| `processing/upload_queue.py` | Giving an upload its place, file and turn |
| `processing/departure.py` | Waiting for a request's client to leave |
| `processing/checking.py` | Running the check and filling programs and reading their answers |
| `processing/limited_process.py` | Running a program in a new process, within limits |
| `processing/document_maker.py` | Making a filled document from a stored template |
| `processing/hourly.py` | Running work every hour, for as long as the app runs |
| `processing/pdf/` | Turning a filled document into a PDF through the converters |
| `processing/pdf/making.py` | Making a PDF for a client that still waits |
| `processing/pdf/converters.py` | The converters' folders, and one document's way through them |
| `processing/pdf/dispatcher.py` | Who gets a free converter, and the limits of waiting |
| `processing/pdf/sockets.py` | Each folder's socket, and one connection at a time |
| `processing/pdf/conversation.py` | One connection: what is sent, and when an answer is taken |
| `processing/pdf/wire.py` | The lines and lengths, and their limits |
| `library/` | Keeping templates and their files, with the recycle bin |
| `library/template_library.py` | Adding and finding templates |
| `library/template_store.py` | Keeping each template and its file together, by the order of its steps |
| `library/template_names.py` | Which template names are one name, and how an equal one is numbered |
| `library/recycle_bin.py` | Deleting, listing, restoring and removing templates |
| `library/bin_days.py` | Counting the days of the recycle bin |
| `library/file_cleanup.py` | Removing the files that no template uses |
| `library/restore_marker.py` | Remembering that a restore has not finished |
| `library/file_folder.py` | The files on disk, each named by its fingerprint |
| `library/database/` | Keeping templates in a database. Only this package may import SQLAlchemy. No app or converter module may import Alembic |
| `library/database/operations.py` | The operations on templates and the list of their files |
| `library/database/bin_operations.py` | The operations on the templates of the recycle bin |
| `library/database/tables.py` | The classes that the tables are mapped to |
| `library/database/rows.py` | Reading stored rows back as templates |
| `library/database/values.py` | The plain values that the operations give their callers |
| `library/database/adapter.py` | What the operations need from the database that they run on |
| `library/database/sqlite/` | What only SQLite does. Only this folder may import `sqlite3`, which lint enforces |
| `library/database/sqlite/adapter.py` | Running the operations on the library's file, and its first start |
| `library/database/sqlite/connection.py` | Opening SQLite with the settings that keep data safe, and copying it |
| `library/database/sqlite/table_format.py` | The SQLite tables, and which format can be opened |
| `library/database/sqlite/inspection.py` | Checking a database, and settling one that is replaced |
| `library/database/sqlite/soundness.py` | Saying whether a database is damaged |
| `word/` | Word files and the values that fill them, with no knowledge of HTTP or storage |
| `word/check.py` | The program that checks one document in its own process |
| `word/fill.py` | The program that fills one document in its own process |
| `word/opening.py` | Checking a Word file and opening the parts that can hold fields |
| `word/date_starts.py` | Deciding the starting value of each date field after the check |
| `word/package/` | Opening a Word file: its zip, parts and XML |
| `word/fields/` | Listing fields, their starting values and what stays as it is |
| `word/places/` | Finding the places where a value goes in a document |
| `word/values/` | Checking answers and writing them as Word does |
| `word/filling/` | Writing answers into a checked document |
| `word/rules/` | What a document can hold |
| `word/isolation/` | Locking down the process that works on a document |

Imports go one way: `web/` uses `processing/`, which uses `library/`, which uses
`word/`. Lint fails when one of the last three imports from a part before it, and
when the app and the converter service import each other. Only the converter
tests for rendering and links may import the app. Lint also rejects cycles
between folders or files in `word/`, even through other imports.

The app reaches its library through SQLAlchemy and keeps it in SQLite. Only
`web/dependencies.py` and `backup/` choose SQLite, and saved copies are SQLite
files. The operations also run on Postgres, but only in the
[tests](getting-started.md#tests-on-postgres): the app ships no adapter for it, and
power cuts, damage and backups are not tested there.

The store, the two work queues and the document programs are
[lifespan dependencies](https://fastapi.tiangolo.com/advanced/lifespan/): each
application creates its own at startup. Tests replace settings and the clock
through `app.dependency_overrides`, and start the application before calling it.
Keep blocking work in `def` operations or a thread pool.

## Compatible changes

These changes keep existing clients working.

- A new operation.
- A new optional request parameter or property.
- A new response property.
- A new error code or notice code on an existing status.

Removing or renaming anything, changing a type or a status code, making an
optional input required or a response property optional, and narrowing what a
request may hold are breaking changes. So is a new field type, because clients
must know how to ask for its value.

Clients must cope with error codes and notice codes they do not know. Show the
response's `message`, and decide by the status code when the code is unknown.

## Generated models

The generated Python model file has narrow exceptions for class docstrings
and direct symbol imports. Model docstrings affect the published schema, so
model descriptions come from OpenAPI. The generator emits direct symbol
imports. Keep other style and strict type checks enabled and review these
exceptions whenever generation changes.
