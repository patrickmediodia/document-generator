# Templates

The API keeps Word templates and the fields found in them. See
[openapi.yaml](../openapi.yaml) for the operations. It has no login, so it accepts
requests only for `localhost`, `127.0.0.1` or `[::1]`, and refuses uploads and
deletions from other websites. The development and preview servers do not let
pages from other origins read its responses. Keep the server bound to
`127.0.0.1`.

## Data directory

Templates, including the uploaded files, are stored in `templates.sqlite3` in
`backend/data`, which Git ignores. Set `DOCGEN_DATA_DIR` to use another
directory. A relative path starts from the directory the server is started in.
The server creates the directory, and does not start if it cannot write to it or
if a newer version of the app wrote the data.

To remove every template, stop the server and delete the data directory. A
single template can be deleted through the API, which also overwrites it in the
database file. The uploaded file name appears in the server's local access log.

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

| Limit | Value |
| --- | --- |
| Uploaded file | 10 MB |
| Entries in the package | 2,000 |
| Expanded size | 100 MB |
| XML in all parts together, expanded | 20 MB |
| One run of XML text, and XML nesting | 10 million bytes, 256 levels |
| Fields | 500 |
| A chart's workbook, expanded | 10 MB |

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

## Checking uploads

Each file is checked in a new process, and is kept in memory only until it is
accepted. An upload whose client has left before its check starts is dropped. One
whose client leaves during the check is stored if it passes. Stopping the server
waits for the uploads it has already accepted, which can take up to about a
minute.

| Limit | Value | Refusal |
| --- | --- | --- |
| Uploads received, waiting or being checked | 16 | 503 `server_busy` |
| Checks at once | 3 | Others wait, first come, first served |
| Time for a body to arrive | 30 seconds | 503 `server_busy` |
| Wait for a turn | 10 seconds | 503 `server_busy` |
| Time for a check | 10 seconds | 422 `check_failed` |
| Address space of a check | 768 MB | 422 `contents_too_large` |
| Answer of a check | 8 MB | 422 `check_failed` |

Run one server process. The limits apply to each process, so more processes allow
more uploads and need more memory. Allow about 2 GB of free memory: three checks
can use about 1.6 GB together, and waiting uploads about 160 MB, or twice that
for a moment.

On Linux, a check cannot open a file or connection, start a process, write a
file, leave a memory dump or read the server's memory. If a limit cannot be set,
nothing is accepted. **Outside Linux, a check has only its own process and the
time limit**, and the server warns about this when it starts. That is not tested
on macOS or Windows. Do not run the server as root: root is exempt from some of
these limits. The server does not start if it cannot check a built-in
sample document.

A check still runs as the same user as the server. An attack that takes over the
XML or ZIP parser could delete or rename that user's files or signal the server.
Keep `lxml` up to date. Anyone who can reach the app can also fill the disk or
keep the queue busy.
