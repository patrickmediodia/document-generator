# Document Studio

Turn any Word document into a form. Upload it once, fill in the form whenever you
need a new copy, and download the result as Word or PDF. Use it for contracts,
invoices, offer letters and anything else that you write again and again.

The Word file keeps the template's formatting, and everyone who uses the app shares
one library of templates. Preview each template as you uploaded it, with its empty
fields as boxes, before you open the form.

![Template gallery with first-page thumbnails, including the offer letter with its uploaded date, name and address, and other templates with their fields as named boxes](docs/images/gallery.png)

![Offer letter in the PDF viewer, with its uploaded dates, name, job title and department, and named boxes for its empty fields](docs/images/preview.png)

![Offer letter form starting with the candidate, job title, department and dates that the template holds](docs/images/form.png)

## Start the app

**Keep sign-in off and the app private to this computer.** Anyone who can
reach it can see, use and delete every template. Keep it off the network
and the internet. See
[sign-in restrictions](docs/security/authentication.md).

If you’re testing sign-in locally, see
[using a shared computer](docs/user-guide/using.md#sign-in-on-a-shared-computer).

Use Docker 28 or later, or [Podman 5 with docker-compose](docs/deployment/containers.md#install).
The app has been tested on Linux. Windows and macOS are untested.

Run this in the project's folder with Docker, then open <http://127.0.0.1:8000>.

```sh
docker compose -f docker/compose.yaml up --build --detach --wait
```

## Make a template

In Word, type a name in double braces for each text box. The form asks
once for each name, even if you use it several times.

```text
This agreement is between {{company_name}} and {{client_name}}.
```

Save the file as `.docx`, choose **Upload** and select the file. Open its
card and choose **Use this template**. Fill in the two names and choose
**Download Word file**.
See [Using the app](docs/user-guide/using.md) for dates, lists and other fields.

## Your documents stay with you

- Everything stays on the computer that runs the app. It keeps your templates, but
  not your answers or finished documents.
- A deleted template stays in the recycle bin for 30 days, and everyone can restore
  it. After that it can still leave traces on the disk, so encrypt the disk if your
  documents are private. See [deleting](docs/user-guide/templates.md#deleting).

[Browse all guides](docs/README.md) for file limits, backups, recovery and development.
