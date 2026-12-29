# Templates

The API keeps Word templates and the fields found in them, and fills them. See
[openapi.yaml](../openapi.yaml) for the operations. It has no login, so it accepts
requests only for `localhost`, `127.0.0.1` or `[::1]`, and refuses uploads,
deletions and filling from other websites. The development and preview servers do not let
pages from other origins read its responses. Keep the server bound to
`127.0.0.1`.

## Data directory

Run from source, the app keeps the library in `backend/data`, which Git ignores.
Set `DOCGEN_DATA_DIR` to use another directory. A relative path starts from the
directory the server is started in. The server creates the directory. A
[container](containers.md) keeps the library in its volume.

```text
data/
  templates.sqlite3     names, dates, fields and which files there are
  files/b8/b832002d…    each uploaded file, named by its fingerprint
  restore.unfinished    only after an interrupted restore, until the next start
```

Only the user who runs the app can read the database and the files. The `files`
folder may be a link, for example to a larger disk. Use a disk of the computer
itself, not a network drive: there, locks and flushing cannot be relied on, and
two computers could run the app on one folder.

A crash or power cut cannot leave a template without its file, as long as the
disk keeps what it confirms and nobody changes the folder by hand. A start
removes what an interrupted upload, deletion, save or restore left behind.

The app removes no file while its database is damaged. It checks that before each
clean-up that has something to remove. What can be read still works, and the
server's log says what to do: see
[a damaged database](containers.md#a-damaged-database).

If a file is damaged or missing all the same, filling its template fails with
`template_file_damaged`, while the list and the other templates work. The
server's log names the file. Upload the same file again to repair it: the
template keeps its name and date.

If the database holds a template that cannot be read, the list leaves it out and
shows the others. The server's log names its row. A newer version of the app may
have made it, so delete nothing yet: see
[when save makes no copy](containers.md#when-save-makes-no-copy).

To save, check or restore the library, see
[the container's commands](containers.md#save). Run from source, the same
commands work in `backend/api/`, with `DOCGEN_BACKUP_DIR` naming the folder:

```sh
DOCGEN_BACKUP_DIR=/path/to/backup uv run --locked python -m app.backup save
```

Copying the data directory by hand is safe only while the app is stopped. A copy
made while it runs can mix old and new.

## Room for templates

The stored files may take 50 GB together. `DOCGEN_LIBRARY_LIMIT_GB` sets another
whole number of gigabytes above 0, and any other value stops the start. It is a
safety limit: the names and fields in the database do not count. A container
takes it from [`docker/.env`](containers.md#install). An upload is
refused with status 503 and nothing of it is stored in two cases:

| Code | When | What to do |
| --- | --- | --- |
| `library_full` | The file does not fit under the limit, which the recycle bin counts toward | Delete templates for good from the recycle bin, or raise the limit |
| `disk_full` | Less than 1 GB is free on the disk of the database or of `files` | Make room on that disk |

Listing, filling and deleting go on. A file that the library has already needs
no room under the limit, so it can be uploaded again, also to repair it. A
repair writes the file, so it still needs the free disk.

## Deleting

Deleting a template moves it to the recycle bin, where it cannot be opened or
filled. It can be restored, and comes back with a number behind its name if
another template has that name by then. The app removes it for good after 30
days, or at once when someone selects "Delete for good" there.

In the page, the message after deleting has "Undo". The gallery's "Recycle
bin" lists what is in it, and restores or deletes for good. Restoring is also
offered after uploading a file that is in the bin, in an open form of a deleted
template and at its address. If another template has its name by then, the page
offers that one first. See [openapi.yaml](../openapi.yaml) for
`/api/recycle-bin`.

The app counts the days that it runs on: each hour, the first time one hour
after a start, it looks at the date in UTC. So time while it is switched off does
not count, and a wrong clock costs at most one day each time it jumps.

Removing for good removes the file and overwrites the template's details in the
database. If the file cannot be removed, the template is gone all the same, the
server's log names the file, and the app tries again within an hour. The same
happens while the database is damaged.

**The app does not overwrite the file,** nor the temporary copy of the details
that SQLite makes while it saves. The system only marks their space as free, so
someone with the disk and special tools may recover the file or its details
until the space is used again. Overwriting first would not reliably help on
modern disks. To protect deleted and stored documents, encrypt
the computer's disk, for example with LUKS on Linux. Copies that you made of the
library keep deleted templates, also those of the recycle bin.

To remove every template, stop the server and delete the data directory, and the
folder that `files` links to if it is a link. The uploaded file name appears in
the server's local access log.

## When the app does not start

The message says what to do. A refused start changes no template or file. A
library that can be read is opened also on a full disk.

| Reason | What to do |
| --- | --- |
| `DOCGEN_LIBRARY_LIMIT_GB` is not a whole number above 0 | Correct it, or leave it unset |
| The library cannot be opened | Check that the app can read and write it and that its disk has room, or [restore](containers.md#restore) a saved copy |
| The database belongs to something else | Choose an empty directory, or a new volume for the container |
| Another copy of the app holds the library | Stop it, or wait |
| `files` is not a folder | Move it away, and put the library's folder there |
| Files without a database, or a database with templates without files | Put back what is missing, or connect the disk that holds the files |
| A newer version of the app wrote the library | Start that version |
| The library was made before version 0.1.0 | Start version 0.1.0 once, which upgrades it, then start this version again |
| A test version of the app made the library | Choose an empty directory and upload the templates again |
| SQLite cannot flush folders, as in some systems' own Python | Use the Python that uv installs, or the app's container |

## Updating and going back

The library has a format number, now 4, as in version 0.1.0. This version changes
nothing in such a library or its copies. Before you update, stop the app and save
a copy. Run from source, in `backend/api/`:

```sh
DOCGEN_BACKUP_DIR=/path/to/backup uv run --locked python -m app.backup save
```

To go back to version 0.1.0, stop the app and start that version. It has every
template, also those added since the update.

A version that stores the library another way cannot open it. To go back to one,
stop the app, restore a copy that was saved before the update, and only then
start the older version. The restore deletes the templates that were added since
the copy was saved, so first save those in a copy of their own:

```sh
DOCGEN_BACKUP_DIR=/path/to/backup uv run --locked python -m app.backup restore 20261225-090000
```

`save` prints the copy's name. A container has
[its own steps](containers.md#go-back).

A library in format 3, from before version 0.1.0, is refused and left as it is.
Start version 0.1.0 once, which upgrades it, then start this version. A copy in
that format is refused too: restore it with version 0.1.0, start that, and save
again.

Formats 1 and 2, of test versions of the app, are not upgraded: the files were
inside the database, and no library with real templates is in either. Before
updating from one, stop the app and keep a copy of its directory. Then start with
an empty directory and upload the templates again. To go back to such a version,
start it with the old directory.
A version that does not know a notice of a template, such as one about
equations, a field that starts empty, different titles or names that were left,
answers 503 `storage_unavailable` when that template is opened or uploaded
again. A newer version of the app can open it, so delete nothing if you can start
that version again. If you stay on this one, delete the template for good and
upload the file again. A stored template also gets the new notices of a newer
version only that way.

A template stored by a version without starting values has none: its fields start
empty. A template stored by a version without `differs` shows no hint under a box
that is ticked in only some places. To read either, delete the template for
good and upload the file again. The same applies to a stored check box that
holds more than its symbol: it can no longer be filled, and the template's
documents answer 422 `invalid_answers` until then. Keep the Word file first: the
app doesn't give it back.

A container keeps its library in a volume. The app does not start on a volume
that a test version made. `docker compose -f docker/compose.yaml down --volumes` removes it, with every
template in it.

## Fingerprints

The same file is stored once, under any name. Uploading a file that is already
in the library answers 200 with the stored template, where a new file answers
201. The stored template keeps its name and date. A file whose template is in the
recycle bin is not restored by this: the answer says when it was deleted.

No two templates have one name. A new file under a name that is taken is stored
with a number, as in "Invoice (2)". Capitals, extra spaces and the way an accent
is written make no difference. A name that would be over 255 characters with its
number is shortened.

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
fields, delete the template for good and upload the file again.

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
Equations are not filled. The `notices` also name `{{name}}` text inside one,
though not in every case, such as in locked content or past 50 notices.

Some places are never filled. For each kind there is one notice, which quotes up
to five names and counts the others, up to 1,000.

| Kind of place | Read from | Code |
| --- | --- | --- |
| Link address | Link targets, also with `%7B%7B`, and `HYPERLINK` instructions, without their tooltips | `name_left` |
| Comment | The comments | `name_left` |
| Picture description | The description and title of drawings and older pictures | `name_left` |
| Document properties | Title, subject, company and custom properties | `name_left` |
| Word field instruction | Every other instruction | `name_left` |
| Older form field or mail merge field | Its name, whether or not it holds `{{name}}`. `ADDRESSBLOCK` and `GREETINGLINE` count too | `unsupported_control` |
| Control without settings | Its words, if it has no names or controls in it | `unsupported_control` |

`{{name}}` text elsewhere, such as in charts, SmartArt, WordArt or a link's
tooltip, is left without a notice.

What a filled control holds is replaced, so nothing in it is reported. The
exception is a link in a control that starts with its text: it stays if the
answer is that text, and a notice says so. A blank answer replaces it.

Controls with one tag make one field. If their titles differ, by more than
capitals, spaces and underscores, its label has the first three, such as
"Street / City", and a `differing_titles` notice names them. Such a field gets
no `starts_empty` notice.

A list's options leave out the entry that asks for a choice, such as Word's
"Choose an item.", in any language. It is known by its form: the first entry has
no display text, where every other entry has one. A list with only Word's entry
offers it, unless the control still shows it as its prompt. In a list that also
has other entries without display text, the filled copy, uploaded again, may offer
fewer options.

A check box control is a field only if it holds no more than its symbol. One that
also holds words, a table, a picture or a note reference is left as it is, and an
`unsupported_control` notice names it.

In Google Docs files, a control tagged `goog_rdk_` and a number, with no title or
kind, is only a wrapper: it is never a field, and its own lock does not count.

A checkbox field's `checked` tells whether the template has the box ticked, read
from the control's state and not from the symbol that it shows. It is `false` if
boxes of one name differ. Its `differs` is then `true`, the `notices` name the
field, and the form says so under the box. Filling does not use `checked`: a box
without an answer is unticked, so send `true` to keep a tick.
A box that LibreOffice saved has lost the names of its symbols' fonts, so one with
symbols of two symbol fonts, such as Wingdings and Wingdings 2, gets the other
state's symbol in the font of the one that it shows.

A text, date, dropdown or combo box field's `start` is what the template's
control already holds. Send it back as the answer to keep it, as the form does
for every field that is left as it started. It is empty for a control that shows
its prompt or only spaces, and for a `{{name}}`.

| Control | `start` | Empty, with a `starts_empty` notice |
| --- | --- | --- |
| Text | Its text, with line breaks and tabs, without deleted tracked text or table rows | It holds something that is not known to be text, such as a table, symbol, footnote, equation, field, comment inside a word of the XML, or `{{name}}` |
| Dropdown | The label that it shows | It shows no label of its options |
| Combo box | The text that it shows | As for text, or the text has a line break |
| Date | The stored date, as `YYYY-MM-DD` | The control stores no date, or shows something else |

Hidden text is read as text, so the form shows it although Word does not. The
two saved forms of a text box count as two places.

A date's text is compared with the stored date, written in the control's format
and language. Capitals, dots and kinds of space do not count, and a month that the
format names can be shortened to three letters or more.

A field also starts empty, with the notice, if its places do not all say the
same, if its start would be over 10,000 characters or if the starts of one
template would be over 200,000. A control that stores its value elsewhere in the
file can show older text than Word, which shows the stored value.

| Limit | Value |
| --- | --- |
| Uploaded file | 10 MB |
| Entries in the package | 2,000 |
| Expanded size | 100 MB |
| XML in all parts together, expanded | 20 MB |
| One run of XML text, and XML nesting | 10 million bytes, 256 levels |
| Fields | 500 |
| List options in all fields together | 20,000 |
| Text of those options: what each shows and what it stores | 1 million characters |
| A chart's workbook, expanded | 10 MB |
| Ways one document writes its dates | 2,000 |

The limit on the text of list options is checked on upload only, so a template
stored by an earlier version still opens and fills. All countries in 80 fields,
as many as the limit on options allows, take under half of it.

These files are refused. Nothing is removed from a file: the message says what to
remove in Word.

- Anything that is not a `.docx` or `.dotx`, including older `.doc` files,
  password-protected files and Strict Open XML.
- Damaged files.
- Files with macros.
- Files with a document type declaration, embedded OLE or ActiveX objects,
  controls, imported file chunks or sub-documents.

## Content rules

| Content | Rule |
| --- | --- |
| Parts of the document | Only [listed kinds](../backend/api/app/word/rules/relationships.py). Add-in panes, toolbars and unknown kinds are refused |
| Linked pictures and other linked content | Refused |
| Labels of parts | A header, footer or link must use a relationship of its own type, and only a link, or the note of where an online picture came from, can use a link's type. Only the attached template can use the attached template's type. A part whose type means XML is checked as XML, whatever its name. A font is used only as a font, a chart's workbook only as its data and printer settings only as such. Thumbnails, signatures and custom data are not used by any element. A diagram's drawing follows the same rules |
| Pictures | A picture must start as PNG, JPEG, GIF, BMP, TIFF, EMF, WMF, compressed EMF or WMF, SVG, WebP, ICO, PCX, JPEG 2000 or JPEG XR, whatever its name. PDF, EPS and every other format are refused: replace such a picture with a PNG or JPEG. A picture written as XML must be an SVG drawing, which gets the SVG rules below. An empty or missing picture is accepted |
| XML | XML in the file must be UTF-8, or UTF-16 with a byte order mark, as Word writes it. It can declare that encoding only, first of all. Without that declaration, nothing in it can look like one. Otherwise the file counts as damaged |
| PDF | The app refuses any document part that starts as a PDF, whatever its name or label |
| Paths between parts | Written plainly: no empty or `.` step, `..` only at the start and never above the package, and no backslash, `#` or `?`. A path to an XML part uses only the letters A to Z, digits, `.`, `_` and `-`, with no step named `_rels`. A file that stores a part under a name with a backslash or an empty, `.` or `..` step counts as damaged |
| Attached template | A path that starts with a drive letter, or `file:///` followed by a drive letter or by one of the folders `Applications`, `Library`, `Users`, `Volumes`, `private`, `data`, `home`, `media`, `mnt`, `opt`, `root`, `run`, `srv`, `tmp`, `usr` or `var`, in any case. Web and network addresses and Windows device paths are refused, as are `file:///` paths with `.` or `..` |
| Links | `http`, `https`, `mailto`, `tel` and places in the document. Links to files, shared folders and other schemes are refused, as are relative and empty links. In a link field, only spaces, tabs and line breaks can part words outside quotes |
| Word fields | Only [listed codes](../backend/api/app/word/rules/field_codes.py). Codes that fetch, embed or print outside content are not listed, and neither is a code that another field supplies. `MACROBUTTON` is allowed. The document cannot hold a macro, but a double-click on the button can run a Word command, or a macro already on the reader's computer |
| Online video | Refused, as it holds web page code |
| Mail merge data source | Refused |
| Addresses in VML shapes and SVG pictures | Refused unless they point inside the document. In SVG, this covers stylesheets, `url()` in any attribute, attributes that are addresses, and other attributes and animated values that start with one. Names of namespaces, labels, notes of where a picture was exported and metadata are not addresses |
| HTML inside an SVG picture | Only attributes that cannot fetch or follow anything, such as `style`, `class`, `color`, `width` and `data-*`. `src` and `href` must stay within the picture |
| Scripts in SVG pictures | `script` elements and event attributes, such as `onclick`, are refused. Inkscape adds a script to a picture with a mesh gradient: export it as a PNG, or remove the script |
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

Neither the answers nor the document are stored or logged. For a PDF instead,
see [PDFs](pdf.md).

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
  and both saved forms of a text box. A second form that holds another kind of
  control than the first is not filled.
- A field whose answer is its `start`, when that is not empty, is left as it
  is: text, formatting, chosen list item and stored date. Only its data binding
  is removed, so that stored data cannot replace the text. It does not count
  towards the limit on added text.
- A changed answer replaces everything that the control holds. Bookmarks and
  the marks of comments stay, and so does a table row that a tracked change
  removed. But if a control holds only such a row, the answer replaces it.
- A text, date, list or checkbox answer in a control is not hidden, even where
  the text that it replaces was. A style that hides its text still hides the
  answer, as the answer keeps the style. A `{{name}}` marker that is hidden
  stays hidden, and so does a hidden checkbox whose answer is the tick that it
  already shows.
- A `{{name}}` marker takes the formatting of its first character.
- A filled control stays a control. It loses its prompt and its data binding.
  Text or a tick that the author left in it is replaced, even by a blank answer.
- A date without a format gets the short format of its language. Its language is
  the control's, else that of its text, else the document's, else US English.
  Dates use the Gregorian calendar, and time parts show midnight.
- A weekday is written as the language's full date has it: Finnish has
  "maanantai", not "maanantaina", which means "on Monday".
- A date format with a part that the app cannot write, such as an era or a year
  of another calendar, gives the language's short format instead, so that no
  part of the date is lost.
- Characters that XML cannot hold are left out.
- The result is an ordinary `.docx`, also from a `.dotx`, without a link to an
  attached template. Parts that hold no filled place are copied unchanged. So is
  a file inside the template that no part of the document uses: a template can
  carry an unrelated file into every document made from it.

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
it is accepted. Uploads and documents each have a queue of their own, so neither
waits for the other. Filling takes one turn of the documents queue for two such
processes: one finds the fields again, and one fills them. In between, the app
checks the answers and writes the dates.

A client that leaves while it waits frees its place at once. An upload whose
client has left before its check starts is dropped. One whose client leaves
during the check is stored if it passes. Stopping the server waits for the
uploads it has already accepted, which can take up to about a minute.

| Limit | Value | Refusal |
| --- | --- | --- |
| Open connections, idle ones included | 400 | 503, plain text |
| Uploads received, waiting or being checked | 16 | 503 `server_busy` |
| Uploads checked at once | 2 | Others wait, first come, first served |
| Documents waiting or being filled | 54 | 503 `server_busy` |
| Documents filled at once | 4 | Others wait, first come, first served |
| Time for a body to arrive | 30 seconds | 503 `server_busy` |
| Of a refused body, taken in and thrown away | 1 GB | The connection closes |
| Wait for a turn | 10 seconds | 503 `server_busy` |
| Time for one process | 10 seconds | 422 `check_failed` |
| Address space of one process | 768 MB | 422 `contents_too_large` |
| Answer of a check | 8 MB | 422 `check_failed` |
| Filled document | 48 MB | 422 `check_failed` |

A refusal can come before the whole file has arrived. The app answers at once,
then throws the rest away and closes the connection, at the latest 30 seconds
after the request began.

The server program keeps the first limit, set by `--limit-concurrency` where it
is started. Once 400 connections are open, counting the caller's own, it answers
every request at once with 503 and the plain text `Service Unavailable`, not the
API's JSON error. A caller that is still sending a large file sees the
connection reset instead. The health check is refused too, so a container shows
as unhealthy until connections close. The server serves again as soon as they
do. A browser opens about 6 connections, so 50 people stay below the limit. A
connection that never finishes its first lines counts too, and the server does
not end it: whoever holds 400 of those keeps everyone out for as long as they
are held.

Run one server process. The limits apply to each process, so more processes allow
more uploads and need more memory. The container may use up to 5 GB. This is a
ceiling, not memory that is set aside. Two heavy uploads and four heavy fillings
at once took the app to 3.0 GB. The app with 400 connections sending answers
takes about 600 MB, and waiting uploads up to 320 MB for a moment. The app's
process also keeps the date data of each language that it has written, about
278 MB in all after templates with many date formats. The 5 GB covers all this.

Six processes can run side by side, and each still has 10 seconds. So with
several of the heaviest documents at once on a computer with few cores, one that
works alone can be refused with `check_failed`. The message says that it could
not be checked or filled, but the document is not at fault: try it again later.
In a reviewer's test on 2 cores with 4 threads, with other work beside it, none
of six such documents completed. On 4 cores with 1 thread each, 2 did.

Reading a template takes more memory the longer its lists are. The largest answer
that an accepted template gives is about 6 MB, when every limit is full of
characters of 4 bytes, and about 2 MB in Latin letters. With no other work, 390
readers of such a template at once took the app to 2.2 GB, and 0.7 GB in Latin
letters. A template with all countries in 80 lists answers 1.3 MB, and 150
readers of it took 0.8 GB.

On Linux, such a process can only compute, read its input and write its answer.
It asks the system for memory and the time, and ends. Every other system call
[is refused](../backend/api/app/word/isolation/system_calls.py), by a filter that Linux calls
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
who can reach the app can also fill the disk, keep the queue busy or hold
enough connections that everyone else is refused.
