# Templates

The API keeps Word templates and the fields found in them, and fills them. See
[openapi.yaml](../openapi.yaml) for the operations. It has no login, so it accepts
requests only for `localhost`, `127.0.0.1` or `[::1]`, and refuses uploads,
deletions and filling from other websites. The development and preview servers do not let
pages from other origins read its responses. Keep the server bound to
`127.0.0.1`.

## Data directory

Templates, including the uploaded files, are stored in `templates.sqlite3` in
`backend/data`, which Git ignores. Set `DOCGEN_DATA_DIR` to use another
directory. A relative path starts from the directory the server is started in.
The server creates the directory. It does not start if it cannot write to it, if
a newer version of the app wrote the data, or if another copy of the app is
upgrading or writing to the library for more than a few seconds.

To remove every template, stop the server and delete the data directory. A
single template can be deleted through the API, which also overwrites it in the
database file. The uploaded file name appears in the server's local access log.

## Updating and going back

The library has a format number. An update that changes the format upgrades the
library at its first start, in one step that either finishes or changes nothing.
Format 2 adds the hash of every stored file. It reads each file once, changes
none, and needs a few KB of free space. On a full disk an older library does not
start, stays as it was, and the message asks for room.

Before updating, stop every copy of the app, then copy all files in the data
directory. Run only one copy while the library is upgraded. Every start also adds
any hash that is missing and removes any left without its template, so restarting
the app repairs a library that an older copy changed while it was running.

An older version of the app does not start with a newer library. To go back from
format 2, either restore your copy, which loses the templates added since, or
remove the hashes. For that, stop the app and run this in `backend/`:

```sh
uv run --locked python -c "import pathlib, sqlite3, sys; db = sqlite3.connect(pathlib.Path(sys.argv[1], 'templates.sqlite3').resolve().as_uri() + '?mode=rw', uri=True, autocommit=True); db.executescript('BEGIN; DROP TABLE template_hashes; PRAGMA user_version = 1; COMMIT;')" "data"
```

With `DOCGEN_DATA_DIR` set, put that directory in place of `data`, at the end of
the command and inside its quotes. In a POSIX shell, use single quotes around a
directory with `$` or a backtick in its name. The command
removes the hashes and nothing else, and does not touch the stored files. A later
update adds the hashes again. A restored copy from before an update is upgraded
at the next start.

## Fingerprints

The same file is stored once, under any name. Uploading a file that is already
in the library answers 200 with the stored template, where a new file answers
201. The stored template keeps its name and date.

Each template has a `sha256`: the SHA-256 hash of the uploaded file, which the
app calls its fingerprint. To calculate it for a file on your computer, run one
of these, with the file's name in place of `letter.docx`:

| System | Command |
| --- | --- |
| Windows, in PowerShell | `(Get-FileHash letter.docx).Hash` |
| macOS | `shasum -a 256 letter.docx` |
| Linux | `sha256sum letter.docx` |

Capital and small letters mean the same: `Get-FileHash` prints capitals, and the
app shows small letters.

Saving a file again in Word can change its hash, even if the text is the same.
The app then stores it as another template.

Fields are read when a file is stored, and not again when the same file is
uploaded. To have them read anew, for example after an update that finds more
fields, delete the template and upload the file again.

## Accepted files and limits

Upload a `.docx` or `.dotx` file as the request body, with its Word content type
and the file name in the `filename` parameter. For example, with the server
running:

```sh
curl --data-binary @letter.docx \
  -H 'Content-Type: application/vnd.openxmlformats-officedocument.wordprocessingml.document' \
  'http://127.0.0.1:8000/api/templates?filename=letter.docx'
```

Fields come from text, date, dropdown, combo box and checkbox content controls,
and from `{{name}}` text. A document needs at least one. The response's
`notices` list what was left out, such as locked or unsupported controls.

A checkbox field's `checked` tells whether the template has the box ticked, read
from the control's state and not from the symbol that it shows. It is `false` if
boxes of one name differ, and the `notices` then name the field. Filling does not
use it: a box without an answer is unticked, so send `true` to keep a tick. A
template that was stored without `checked` reads as unticked. To read its ticks,
delete it and upload the file again.

| Limit | Value |
| --- | --- |
| Uploaded file | 10 MB |
| Entries in the package | 2,000 |
| Expanded size | 100 MB |
| XML in all parts together, expanded | 20 MB |
| One run of XML text, and XML nesting | 10 million bytes, 256 levels |
| Fields | 500 |
| A chart's workbook, expanded | 10 MB |
| Ways one document writes its dates | 2,000 |

These files are refused. Nothing is removed from a file: the message says what to
remove in Word.

- Anything that is not a `.docx` or `.dotx`, including older `.doc` files,
  password-protected files and Strict Open XML.
- Damaged files.
- Files with macros.
- Files with a document type declaration, embedded OLE or ActiveX objects or
  imported file chunks.

## Content rules

| Content | Rule |
| --- | --- |
| Parts of the document | Only [listed kinds](../backend/app/word/rules/relationships.py). Add-in panes, toolbars and unknown kinds are refused |
| Linked pictures and other linked content | Refused |
| Attached template | A path that starts with a drive letter, or `file:///` and a folder. Web and network addresses are refused |
| Links | `http`, `https`, `mailto`, `tel` and places in the document. Links to files, shared folders and other schemes are refused, as are relative links. In a link field, only spaces, tabs and line breaks can part words outside quotes |
| Word fields | Only [listed codes](../backend/app/word/rules/field_codes.py). Codes that fetch, embed or print outside content are not listed, and neither is a code that another field supplies. `MACROBUTTON` is allowed. The document cannot hold a macro, but a double-click on the button can run a Word command, or a macro already on the reader's computer |
| Online video | Refused, as it holds web page code |
| Mail merge data source | Refused |
| Addresses in VML shapes and SVG pictures | Refused unless they point inside the document |
| Chart workbook | An ordinary `.xlsx` without macros, outside links, data connections or embedded objects. Web links in cells are fine |

Each field is judged as Word could show it: in each alternative that Word saves
for one place, and with each tracked change accepted or rejected. Neighbouring
changes of one kind by one author at one time count as one. Ordinary text, a tab
or a break inside a code counts too, and anything else that shows there, such as
a symbol, a picture or a content control, refuses the document. A field is also
refused if it is not written as Word writes one, is in a namespace other than
Word's usual one, or is nested more than 20 deep. A document whose tracked
changes leave more than 64 ways to read one place is refused: accept or reject
the changes in Word.

A link to a harmful website passes, as does a picture or font made to attack a
bug in Word. Keep Word up to date.

## Filling

`POST /api/templates/{template_id}/documents` takes `{"answers": {field ID:
value}}` and returns the finished `.docx`. A missing answer is blank. For
example:

```sh
curl -H 'Content-Type: application/json' \
  -d '{"answers": {"name:client name": "Ann"}}' -o letter.docx \
  'http://127.0.0.1:8000/api/templates/TEMPLATE_ID/documents'
```

Neither the answers nor the document are stored or logged.

| Field | Accepted | Written as |
| --- | --- | --- |
| Text | Text | As typed, with line breaks and tabs |
| Date | A real date as `YYYY-MM-DD`, or empty | In each place's format and language |
| Dropdown | The label of an option, or empty | The label |
| Combo box | Any text | As typed |
| Checkbox | `true` or `false` | The document's own symbol and font |

| Limit | Value | Refusal |
| --- | --- | --- |
| Request body | 1 MB | 413 `answers_too_large` |
| One answer | 10,000 characters | 413 `answers_too_large` |
| Text added, counting every place, and 20 for each line break or tab | 5 million characters | 413 `answers_too_large` |
| Length of a date format | 100 characters | The language's short format is used |

Filling does the following.

- It fills every place of a field, in the body, tables, headers, footers, notes
  and both saved forms of a text box.
- A `{{name}}` marker takes the formatting of its first character.
- A filled control stays a control. It loses its prompt and its data binding.
  Text or a tick that the author left in it is replaced, even by a blank answer.
- A date without a format gets the short format of its language. Its language is
  the control's, else that of its text, else the document's, else US English.
  Dates use the Gregorian calendar, and time parts show midnight.
- A date format with a part that the app cannot write, such as an era or a year
  of another calendar, gives the language's short format instead, so that no
  part of the date is lost.
- Characters that XML cannot hold are left out.
- The result is an ordinary `.docx`, also from a `.dotx`, without a link to an
  attached template. Parts that hold no filled place are copied unchanged.

Filling does not do the following.

- Locked, unsupported and badly formed items stay as they are.
- A table of contents and other Word fields are not refreshed.
- A digital signature does not stay valid.
- Non-Gregorian calendars are not used.
- Filled controls are not removed.
- A result is not always accepted as a template again. One whose template had
  only `{{name}}` markers has no fields left, and one from a template near the
  upload limits can exceed them.
- Results are tested with LibreOffice, not yet with Microsoft Word.

Filling a place takes more memory than finding it. A document with very many
places, such as 100,000 checkboxes, can be accepted as a template and then be
refused when it is filled: 422 `contents_too_large`, or `check_failed` if the time
runs out first.

## Checking uploads and filling

Each uploaded file is checked in a new process, and is kept in memory only until
it is accepted. Filling takes one turn of the queue for two such processes: one
finds the fields again, and one fills them. In between, the app checks the
answers and writes the dates. An upload whose client has left before its check
starts is dropped. One whose client leaves during the check is stored if it
passes. Stopping the server waits for the uploads it has already accepted, which
can take up to about a minute.

| Limit | Value | Refusal |
| --- | --- | --- |
| Uploads and fillings received, waiting or running | 16 | 503 `server_busy` |
| Checks and fillings at once | 3 | Others wait, first come, first served |
| Time for a body to arrive | 30 seconds | 503 `server_busy` |
| Wait for a turn | 10 seconds | 503 `server_busy` |
| Time for one process | 10 seconds | 422 `check_failed` |
| Address space of one process | 768 MB | 422 `contents_too_large` |
| Answer of a check | 8 MB | 422 `check_failed` |
| Filled document | 48 MB | 422 `check_failed` |

Run one server process. The limits apply to each process, so more processes allow
more uploads and need more memory. Allow about 2 GB of free memory: three such
processes can use about 1.6 GB together, and waiting uploads about 160 MB, or
twice that for a moment.

On Linux, such a process can only compute, read its input and write its answer.
It asks the system for memory and the time, and ends. Every other system call
[is refused](../backend/app/word/system_calls.py), by a filter that Linux calls
seccomp. So it cannot open, delete or change a file, connect, start a program,
or signal or read another process. It turns the filter on, confirms that it
works, and only then reads the document. It also has limits on memory and
processor time, and leaves no memory dump.

The app does not start under Linux if:

- the filter or a limit cannot be set,
- it cannot check and fill a built-in sample document, or
- the processor is not 64-bit Intel or ARM, or Python is 32-bit. A container
  built for another processor and emulated may not start either, so build it on
  the computer that runs it.

**Outside Linux, a check has only its own process and the time limit**, and the
server warns about this when it starts. That is not tested on macOS or Windows.
Do not run the server as root: root is exempt from some of the limits.

The filter does not stop a document that takes over the XML or ZIP parser from
approving itself or returning a harmful finished document, nor an attack on a
flaw in Linux through one of the allowed calls. Keep `lxml` up to date. Anyone
who can reach the app can also fill the disk or keep the queue busy.
