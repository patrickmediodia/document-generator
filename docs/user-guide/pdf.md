# PDFs

**Download PDF** on a template's form gives the filled template as a PDF. It
checks the answers and asks about blank fields as **Download Word file** does,
and requests a `.pdf` file. A PDF can wait for its turn, so the button says
"Preparing…" while you wait. Closing the form asks first and stops preparation.
When you’re signed in, [check your browser’s downloads](using.md#fill-in-a-template)
before closing the form or trying again. A file the browser has already
requested can finish downloading after you close the form.

The page asks for `"format": "pdf"` when [filling](templates.md#filling).

LibreOffice makes each PDF in a container beside the app. PDF downloads need the app
to [run in a container](../deployment/containers.md). The Word download
needs none of this.

**Lines and pages can differ from Word.** LibreOffice is another program, and it
draws some fonts with similar ones, above all Aptos. The Word file stays the
original. If a contract depends on the layout, make its PDF in Word.

**A `DATE` or `TIME` field shows when you downloaded the PDF.** The
[preview](using.md#preview-a-template) shows what is saved in the template, so
the two can differ.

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

[Install the app](../deployment/containers.md#install) with its four converters,
or [choose fewer](../deployment/containers.md#on-a-smaller-computer).
You can also [run without converters](../deployment/containers.md#without-converters).

A converter has no network, sees none of your templates and handles one
document at a time. After each, it ends every process that the document could
have left and empties its temporary files. The app discards filled PDFs after
download. It can keep a [preview PDF and thumbnail](templates.md#data-directory)
of each template as uploaded.

Each converter can use up to 1 GB of memory and two processors, only while it
converts a heavy document. An idle one uses little. The app comes first when the
processors are busy.

## When there is no PDF

| Answer | Why | What to do |
| --- | --- | --- |
| 503 `converter_unavailable` | No converter is connected | See `docker compose -f docker/compose.yaml ps` and `docker compose -f docker/compose.yaml logs converter-1` |
| 503 `server_busy` | Too many people are waiting, the wait was over 10 seconds or a [signed-in download limit](../deployment/containers.md#set-the-download-and-preview-limits) is reached | Try again in a minute |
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

For LibreOffice security fixes, [update the app](../deployment/containers.md#update)
at least monthly. Before returning to a version without converters, follow
[Go back](../deployment/containers.md#go-back).
