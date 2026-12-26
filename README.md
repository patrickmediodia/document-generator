# Documents Generator

Turn any Word document into a form. Upload it once, fill in the form whenever you
need a new copy, and download the result as Word or PDF. Use it for contracts,
invoices, offer letters and anything else that you write again and again.

The Word file keeps the template's formatting, and everyone who uses the app shares
one library of templates. The app is not released yet. A preview of the document
comes after the first release.

![The form of an employment contract, with a text box, a date, two lists and a check box](tests/e2e/screenshots/form-light.png)

## Start the app

You need Docker 28 or later, or Podman 5 with `docker-compose`. Run this in the
project's folder, then open <http://127.0.0.1:8000>.

```sh
docker compose -f docker/compose.yaml up --build --detach --wait
```

It is tested on Linux, not yet on Windows or macOS.
[Running in a container](docs/containers.md) covers updates, backups and problems.

## Make a template

Mark the parts to fill in, in either way or both.

**Type a name in double braces** for a text box. A name used several times is
asked once.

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

Then upload the `.docx` or `.dotx` file, up to 10 MB. Files with macros or a
password are refused. [Using the app](docs/using.md) covers the rest.

## Your documents stay with you

- Everything stays on the computer that runs the app. It keeps your templates, but
  not your answers or finished documents.
- **There is no login.** Anyone who can reach the app can see, use and delete every
  template, so do not open it to a network or the internet.
- A deleted template stays in the recycle bin for 30 days, and everyone can restore
  it. After that it can still leave traces on the disk, so encrypt the disk if your
  documents are private. See [deleting](docs/templates.md#deleting).

## Guides

| Guide | For |
| --- | --- |
| [Using the app](docs/using.md) | Templates, forms and downloads |
| [Running in a container](docs/containers.md) | Installing, updating and backups |
| [Templates](docs/templates.md) | Where files are kept, and every limit |
| [PDFs](docs/pdf.md) | How PDFs are made, and how they can differ from Word |
| [Development](docs/development.md) | Running from source, tests and checks |
| [How changes are made](docs/workflow-kit.md) | Contributing, with [AGENTS.md](AGENTS.md) |
