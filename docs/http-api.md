# HTTP API changes

Start with [openapi.yaml](../openapi.yaml), using the
[OpenAPI 3.1 standard](https://spec.openapis.org/oas/v3.1.0.html). Review the
contract diff before implementing API changes. Identify changed operations,
request and response shapes, status codes and media types. Explicitly review
breaking changes with their affected consumers, migration and rollback plans.
Use the existing planning, risk and approval gates for any change in mandate.

Regenerate the committed Pydantic models and TypeScript types using the
[documented command](development.md#api-contract). Keep references within the
contract file. Generated files must be reproduced by the locked tools, so make
changes through the specification or generation tooling. Keep route handlers
and frontend runtime validation in handwritten code, using the generated
definitions at the API boundary. Treat incoming JSON as unvalidated data.

Add or update public-interface tests for the approved contract, applying TDD
for new behavior. Compare FastAPI's independently generated OpenAPI document
with the specification, check registered operations, and exercise actual
HTTP responses and consumer behavior, including relevant failure cases. Run
the static generation check and the affected tests before handoff. CI runs every
suite.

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
| `web/request_guard.py` | Refusing a document request before its body is parsed |
| `processing/` | Giving work its turn, and running the programs that do it |
| `processing/uploads.py` | Reading a request's body within its limits |
| `processing/work_queue.py` | Giving each upload and filling its place and turn |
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
| `library/database/` | Keeping templates in a database. Only this package may import `sqlite3`, which lint enforces |
| `library/database/sqlite.py` | The operations on templates and the list of files in SQLite |
| `library/database/sqlite_bin.py` | The operations of the recycle bin in SQLite |
| `library/database/sqlite_connection.py` | Opening SQLite with the settings that keep data safe |
| `library/database/sqlite_format.py` | The SQLite tables of each format, and which can be opened |
| `library/database/sqlite_upgrade.py` | Creating a new library, or upgrading an older one, at a start |
| `library/database/sqlite_rows.py` | Reading stored rows back as templates |
| `library/database/sqlite_soundness.py` | Saying whether a database is damaged |
| `word/` | Word files and the values that fill them, with no knowledge of HTTP or storage |
| `word/check.py` | The program that checks one document in its own process |
| `word/fill.py` | The program that fills one document in its own process |
| `word/package/` | Opening a Word file: its zip, parts and XML |
| `word/fields/` | Finding the fields of a document, and what stays as it is |
| `word/values/` | What a field holds at first, and how an answer is written |
| `word/filling/` | Writing answers into a checked document |
| `word/rules/` | What a document can hold |
| `word/isolation/` | Locking down the process that works on a document |

Imports go one way: `web/` uses `processing/`, which uses `library/`, which uses
`word/`. Lint fails when one of the last three imports from a part before it, and
when the app and the converter import each other.

The store, the work queue and the document programs are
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

## Health schema migration

`GET /api/health` still returns HTTP 200 with `application/json` and exactly
`{"status":"ok"}`. The previous published response schema permitted an empty
map with optional arbitrary string keys whose values were `"ok"`. The new
`HealthResponse` schema requires `status` with literal value `"ok"`.
Regenerated clients may need to replace map-shaped types and fixtures lacking
`status` with the named response shape. The operation ID
`health_api_health_get` remains the same. There is no data migration. Revert
the contract, generated definitions, integration, tooling and documentation
together if a rollback is required.
