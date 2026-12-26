# Documents Generator

Turn any Word document into a form. Upload it once, then fill in the form
whenever you need a new copy, and download the result as Word or PDF.

Use it for documents you write again and again, such as contracts, invoices,
offer letters, certificates and leave requests.

> [!NOTE]
> The app is still being built, and this page describes the first full release.
> So far you can
> [keep a library of templates](#your-templates),
> [fill one in](#fill-in-a-template) and download it as a Word file or a PDF.
> The preview comes later.

## What it does

1. **Upload a Word document.** The app finds the parts meant to be filled in.
2. **Choose a template.** Your documents appear as cards that you can search.
3. **Fill in the form.** Each field gets the right input, with a preview of the
   document beside it.
4. **Download the result.** The Word file keeps the original formatting. The PDF
   matches the preview.

## Your templates

The page shows each template as a card with its name, how many fields the app
found and when you uploaded it.

- **Find** one by typing part of its name in the search box.
- **Add** one with **Upload**, or by dropping a `.docx` or `.dotx` file anywhere
  on the page. Upload one file at a time. If the app left anything in the
  document as it was, it lists it once, after the upload.
- **Delete** one with the button on its card. It goes to the recycle bin, and
  the message has "Undo". For 30 days, everyone can restore it from "Recycle
  bin" or delete it there for good.

When something fails, the page says why and what to do next. It follows your
system's light or dark setting, and everything works by keyboard.

## Fill in a template

Select a card to open its form beside the templates. Close it with **Close**,
Escape, a click beside it or your browser's Back button. The form has its own
address, so you can bookmark it or open it in a new tab. Each field appears
once, in the order of the document, and one used in several places says how
often.

A field starts with what the template already holds: the text, date or choice
in its content control, and a tick. Word's prompt is not a value, and a
`{{name}}` field starts empty. Downloading a field with a value unchanged keeps
it as it is in the template, formatting included. Change it, or empty it, and
the document gets your answer. **Clear answers** brings the template's values
back. A field also starts empty if its places differ or the app cannot show what
it holds, and the upload message then names it. A box that is ticked in only
some places starts unticked and says so in the form.

- **Download** with **Download Word file** or **Download PDF**. If fields are
  blank, the app lists them first, and you can download anyway or keep editing.
  A PDF needs the app to [run in a container](#run-in-a-container), and its
  lines and pages [can differ from Word](docs/pdf.md).
- **Start again** with **Clear answers**, which asks first.
- **Close** when you are done. If the form holds changes that you have not
  downloaded, the app asks whether to discard them or to keep editing. Discarded
  answers are gone, and the form opens fresh the next time.

Answers are only kept while the form is open. Reloading or closing the tab loses
them, so the browser asks first in the same cases. Some phone browsers do not
ask.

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
library of templates. It keeps uploaded templates until someone deletes them. It
does not keep your answers or finished documents.

Run from source, the app stores templates in `backend/data`, or in the directory
named by `DOCGEN_DATA_DIR`. To remove them all, stop the app and delete that
directory. A [container](#run-in-a-container) keeps them in its volume.
Deleting a single template does not overwrite its file, and traces of it may
stay on the disk, so encrypt the computer's disk if the documents are private.
See
[templates](docs/templates.md#deleting).

There is no login: anyone who can reach the app can see, use and delete every
template. Do not expose it to a network or the internet.

## Run in a container

With Docker 28 or later, or Podman 5 with `docker-compose`, one command builds
and starts the app. Then open <http://127.0.0.1:8000>.

```sh
docker compose -f docker/compose.yaml up --build --detach --wait
```

The same command starts the converters that make [PDFs](docs/pdf.md).

Templates stay when you update. [Running in a container](docs/containers.md)
covers updating, going back, saving and restoring your templates, a full disk and
where the log is. It is tested with Docker on Linux and, by hand, with Podman on
Linux, not yet on Windows or macOS.

## Run from source

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and
[Node.js](https://nodejs.org/) 22.12 or later (20.19+ also works). Start the API
in one terminal.

```sh
cd backend/api
uv python install 3.14
uv sync --locked
uv run --locked uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --limit-concurrency 400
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

Run `./scripts/check-static.sh` and the tests of what you changed. CI runs every
suite on each pull request. See
[what to run and where tests belong](docs/development.md#check-the-code).

### Browser tests

See the [browser setup](docs/development.md#browser-tests).

### Check one stack

See the [commands for one stack](docs/development.md#check-one-stack).
