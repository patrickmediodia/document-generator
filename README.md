# Documents Generator

Turn any Word document into a form. Upload it once, then fill in the form
whenever you need a new copy, and download the result as Word or PDF.

Use it for documents you write again and again, such as contracts, invoices,
offer letters, certificates and leave requests.

> [!NOTE]
> The app is still being built, and this page describes the first full release.
> So far, `main` has the app's Fluent UI shell and its connection to the API.
> [Uploading templates](https://github.com/patrickmediodia/document-generator/issues/50)
> is in progress, and the [gallery](https://github.com/patrickmediodia/document-generator/issues/53)
> is next.

## What it does

1. **Upload a Word document.** The app finds the parts meant to be filled in.
2. **Choose a template.** Your documents appear as cards that you can search.
3. **Fill in the form.** Each field gets the right input, with a preview of the
   document beside it.
4. **Download the result.** The Word file keeps the original formatting. The PDF
   matches the preview.

## Make a template

Mark the parts to fill in with either method, or use both in one document.

**Type a name in double braces.** This is the quickest way, and gives a text box.

```text
This agreement is between {{company_name}} and {{client_name}}.
```

**Add content controls** from Word's Developer tab for other kinds of field.

| In Word | In the form |
| --- | --- |
| Plain or rich text | Text box |
| Date picker | Date |
| Drop-down list | List of choices |
| Combo box | List of choices, or type your own |
| Check box | Check box |

If a name in braces appears several times, the form asks for it once and fills in
every place.

Templates can be `.docx` or `.dotx` files up to 10 MB, with up to 500 fields.
Unpacked, a file can hold up to 100 MB, of which 20 MB can be text markup (XML).
Files with macros, password protection, embedded objects or content that reaches
outside the document, such as linked pictures or links to shared folders, are
refused. Web, email and phone links are fine. See
[templates](docs/templates.md) for every limit and refusal.

## Your documents stay with you

The app runs on your own computer, and several people can use it with one shared
library of templates. It keeps uploaded templates until someone deletes them. It does not keep your answers or finished documents.

Templates are stored in `backend/data`, or in the directory named by
`DOCGEN_DATA_DIR`. To remove them all, stop the app and delete that directory.

There is no login: anyone who can reach the app can see, use and delete every
template. Do not expose it to a network or the internet.

## Try it

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and
[Node.js](https://nodejs.org/) 22.12 or later (20.19+ also works).

### Run locally

Start the API in one terminal.

```sh
cd backend
uv python install 3.14
uv sync --locked
uv run --locked uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Start the app in a second terminal, then open <http://localhost:5173>.

```sh
cd frontend
npm ci
npm run dev
```

## For developers

The app uses React with [Fluent UI](https://storybooks.fluentui.dev/react/) and a
Python API built with [FastAPI](https://fastapi.tiangolo.com/). Start with
[AGENTS.md](AGENTS.md), [how changes are made](docs/workflow-kit.md) and
[API changes](docs/http-api.md).

### Check the code

Run `./scripts/check-static.sh`, `./scripts/test-unit.sh` and
`./scripts/test-browser.sh`. See
[what they cover and where tests belong](docs/development.md#check-the-code).

### Browser tests

See the [browser setup](docs/development.md#browser-tests).

### Check one stack

See the [commands for one stack](docs/development.md#check-one-stack).
