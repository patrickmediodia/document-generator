# PDFs

**Download PDF** on a template's form gives the filled template as a PDF. It
checks the answers and asks about blank fields as **Download Word file** does,
and saves `{name}.pdf`. A PDF can wait for its turn, so the button says
"Preparing…" until it arrives. Closing the form asks first, and then stops it.

The page uses `POST /api/templates/{template_id}/pdfs`, which takes the same
request as [filling](templates.md#filling).

LibreOffice makes each PDF, in containers beside the app. So PDFs need the app
to [run in a container](containers.md). The Word download
needs none of this.

**Lines and pages can differ from Word.** LibreOffice is another program, and it
draws some fonts with similar ones, above all Aptos. The Word file stays the
original. If a contract depends on the layout, make its PDF in Word.

**Burmese and Khmer lose letters in a PDF.** Some vowel signs and letters are
missing, also on a page with nothing else. Use the Word file for these two.

**Some signs in Wingdings are missing beside a word that is not in Latin
letters.** Boxes, ticks, crosses, telephones, envelopes and simple arrows are
drawn. For another sign, or one in Webdings or Wingdings 3, use the Word file.

**Letters can overlap in two rare cases.** Check the PDF, or use the Word file,
when:

- one line has three or more scripts that Calibri lacks, such as Hindi, Thai and
  Chinese. Latin, Greek and Cyrillic don't count.
- an emoji follows a Hebrew or Arabic word without a space.

**Check equations and charts in a PDF.**

- A word in an equation that LibreOffice takes for one of its own commands is
  not drawn as typed. `sum`, `int` and `prod` become ∑, ∫ and ∏, and these and
  `lim` get a red ¿. Words that Word holds as **Normal Text** in the equation
  stay as typed.
- A column chart is drawn from the data that Word keeps in the file. Other kinds
  of chart are not checked, and colors and labels can differ.

## What runs

The usual command builds and starts the app and four converters. The first build
downloads LibreOffice and fonts, so it takes a few minutes and needs an internet
connection.

```sh
docker compose -f docker/compose.yaml up --build --detach --wait
```

Compose's warning about a `bind` option is
[harmless](containers.md#install).

A converter has no network, sees none of your templates and handles one
document at a time. After each, it ends every process that the document could
have left and empties its temporary files. The app keeps no PDF.

Each converter can use up to 1 GB of memory and two processors, only while it
converts a heavy document. An idle one uses little. The app comes first when the
processors are busy.

### On a smaller computer

Choose the number of converters by your free memory. At most, the app takes
5 GB and each converter 1 GB, so two converters need up to 7 GB and four up to
9 GB. These are ceilings, not what the app and converters normally use.

Two converters are enough for a few people. Name what to start, each time:

```sh
docker compose -f docker/compose.yaml up --build --detach --wait app converter-1 converter-2
```

Converters that an earlier command started keep running. Stop them once:

```sh
docker compose -f docker/compose.yaml stop converter-3 converter-4
```

For more than four, add an entry and its volume in
[`docker/compose.yaml`](../docker/compose.yaml), with `z` on both of its mounts
as on the other four, add its folder to
`DOCGEN_CONVERTER_FOLDERS` there, and make that folder in
[`app.Dockerfile`](../docker/app.Dockerfile).

With three or more, one template uses at most two converters at once. With two,
it uses one, so another template never waits behind it.

### Without converters

If the converters cannot be built, for example without a connection to Debian,
start the app alone. Everything except PDF works.

```sh
docker compose -f docker/compose.yaml up --build --detach --wait app
```

The app never waits for a converter. PDFs work as soon as one has connected,
also after it restarts.

## When there is no PDF

| Answer | Why | What to do |
| --- | --- | --- |
| 503 `converter_unavailable` | No converter is connected | See `docker compose -f docker/compose.yaml ps` and `docker compose -f docker/compose.yaml logs converter-1` |
| 503 `server_busy` | Too many people are waiting, or the wait was over 10 seconds | Try again in a minute |
| 422 `conversion_failed` | The document is too slow, too large or made LibreOffice fail | Download the Word file and save it as a PDF in Word |

| Limit | Value |
| --- | --- |
| Filled document that can be converted | 20 MB |
| PDF | 25 MB |
| Time to convert | 20 seconds |
| Requests waiting for a converter | 50, with 100 MB of documents together |
| Whole request | 55 seconds, after the answers have arrived |

A request first takes its turn to fill the document, so
[its limits](templates.md#checking-uploads-and-filling) apply too. Waiting for a
converter holds none of them.

## Updates

LibreOffice has frequent security fixes. The project changes a date each month
in [`docker/converter.Dockerfile`](../docker/converter.Dockerfile), so that the usual update
installs the newest one. **Update the app at least monthly**, with the same
command.

## Going back

To run a version of the app without converters, add `--remove-orphans` to the
command, which also removes the converters' containers. No data changes.
