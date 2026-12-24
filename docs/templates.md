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

These files are refused.

- Anything that is not a `.docx` or `.dotx`, including older `.doc` files,
  password-protected files and Strict Open XML.
- Damaged files.
- Files with macros.
- Files with a document type declaration, embedded OLE or ActiveX objects,
  imported file chunks, external links other than hyperlinks and the attached
  template, or field codes that fetch or run outside content. Charts with an
  ordinary embedded workbook are accepted.
