# Recover preview PDFs and thumbnails

Keep the data directory private. Preview PDFs and first-page PNGs show each
template as uploaded, so they can contain private text and pictures, including
values left in its fields. Never serve the `gallery` folder directly.
Use [save](containers.md#save) for backups and the
[emergency copy](containers.md#emergency-copy) if it fails.

## If preparation stalls

1. Check that a [converter](containers.md#on-a-smaller-computer) is running
   from the same release as the app. After a protocol mismatch, replace the
   mismatched converters and restart the app to enable pictures again.
   A reconnect alone can restore PDF service.
   Downloads take priority and can interrupt preparation. An interruption or
   outage leaves work for a later scan without spending a retry.
2. Check disk space. Allow up to 2 GiB for gallery files and staging, plus
   at least 1 GiB of free space. Each PDF can take up to 25 MiB. Each PNG
   must fit both 512 × 512 pixels and 128 KiB.
3. Check for [storage conflicts](#storage-conflicts).
4. Allow time for a full scan. At startup the app checks all active uploads,
   including earlier ones. After a scan it waits up to 30 seconds or until an
   upload wakes it. A large library or busy converters can delay results.

The app makes a copy of the upload that shows
[what the file holds](../user-guide/using.md#preview-a-template). Writer exports
the PDF from it first, then opens the same copy again for page one. Both exports
share 20 seconds. If only the PNG is missing, an idle scan makes that copy again
and exports only the PNG.
[Some templates](../user-guide/using.md#your-templates) cannot have a thumbnail.

The app counts PDF and PNG failures separately. After a failure,
it waits at least 30 seconds before the first retry and at least 5 minutes
before the second. Three failures exhaust the retries. Restarting preserves
the count.

## After an update

An update can change how previews are made. The app then makes every preview PDF
and thumbnail again from the stored uploads, also for templates that used up
their retries. Upload nothing again. Until its turn, a template has no preview
or thumbnail, so allow time for a large library.

This happens once when you update from a version whose previews had empty
fields or showed `{{name}}` as typed, or from one that showed no thumbnail for a
template with comments or tracked deletions. Restarting the same version keeps
the previews and retry counts.

## Retry an exhausted template

Uploading the same file again reuses its ID. An edited file creates another
template. To retry the original after fixing the cause, follow these steps.

1. Open the template's form. Copy the UUID after `/templates/` in its address.
2. Stop the app and wait for any backup or restore to finish. For Compose, run
   `docker compose -f docker/compose.yaml stop app` in the app's folder.
3. Replace `TEMPLATE_ID` with that UUID. Set `output=png` for a thumbnail
   or `output=pdf` for a preview PDF. Run the following in one shell.

```sh
id=TEMPLATE_ID
output=png
reset_retries='
import sys
import uuid

from app import config, errors
from app.library import gallery, library_use
from app.web import dependencies

if len(sys.argv) != 3 or sys.argv[2] not in ("png", "pdf"):
    sys.exit("Choose png or pdf.")
settings = config.read_settings()
directory = settings.data_directory
try:
    identifier = uuid.UUID(sys.argv[1])
except ValueError:
    sys.exit("Check the template UUID.")
if not (directory / "templates.sqlite3").is_file():
    sys.exit("Check the data directory.")
try:
    with library_use.alone(directory):
        store = dependencies.get_store(settings, config.read_library_limit())
        worker = gallery.Gallery(store, directory)
        print(worker.requeue(identifier, picture=sys.argv[2] == "png"))
except errors.LockedError:
    sys.exit("Library busy. Wait and try again.")
except (OSError, errors.StorageError):
    sys.exit("Check the library and gallery storage.")
'
```

### Run the reset

In the same shell, run **one** command.

For Compose, use the current app image and the
[configured backup folder](containers.md#save).

```sh
docker compose -f docker/compose.yaml run --rm -T --entrypoint python backup -c "$reset_retries" "$id" "$output"
```

From source, run as the app user in `backend/api`. If you set
`DOCGEN_DATA_DIR`, export the same absolute path first.

```sh
uv run --locked python -c "$reset_retries" "$id" "$output"
```

### Check the result

| Result | What to do |
| --- | --- |
| Reset exhausted retries | Allow the next scan with an idle converter to retry. |
| No exhausted retries | Leave the current record alone. No retries were reset. |
| No active template | Check the UUID, library and recycle bin. |
| Library busy | Keep the app stopped, wait and retry. Never restore a backup to clear a lock. |
| Check the library and gallery storage | Check permissions, space and storage conflicts. |

When done, restart the app. For Compose, run
`docker compose -f docker/compose.yaml start app`.

## Storage conflicts

The app reserves these names directly inside the data directory (`/data`
in Compose). Keep them all out of emergency copies, even with an older app.

- `gallery/` including its `owner` file
- `gallery.owner`
- `gallery.key`, `gallery.key.part` and `gallery.retired`

Preparation pauses if any name is taken at first setup, or if `gallery/owner`
and `gallery.owner` are missing or differ. With intact
ownership files the app can recover a lost key on its own.

Stop the app and identify each conflicting item with its owner. Leave unknown
items untouched. Have the owner relocate unrelated items safely. Never create
or edit ownership files to force a match. If setup was interrupted, move only
confirmed gallery items aside as below. Restart once the names are free.

## Roll back

**Detach the gallery before starting any build that cannot purge both PDFs
and PNGs.** This includes the previous PDF-only build, even though the
database format is unchanged. For a compatible build, keep the gallery and
follow [Roll back the download change](containers.md#roll-back-the-download-change).

Keep sharing off. [Save the current library](containers.md#save) and record
the full
[fingerprints](../user-guide/using.md#compare-files) of your test templates.

1. Let downloads finish, then stop the app and converters. Wait for any
   backup or restore to finish. With Compose, run
   `docker compose -f docker/compose.yaml stop`.
2. Move all confirmed [gallery items](#storage-conflicts) together into a new
   private directory **outside the data directory, backup folders and any
   other tree you copy**. In Compose, use the host's volume tools for
   `documents-generator_templates`. Renaming inside the volume leaves private
   files in reach of older copy commands. Leave the database, its recovery
   files and uploads in place. If any item is uncertain or a move fails, stop.
3. Verify that none of the listed names remain. Keep using this version's
   [emergency copy exclusions](containers.md#emergency-copy) while rolled back.
4. Follow the [source](containers.md#from-source) or
   [Compose](containers.md#go-back) steps to start the previous matching app
   and converters with their matching settings and clients.
5. Reload open tabs. On the PDF-only build, check for document icons.
   Compare old and new uploads with the recorded fingerprints. Check both
   fingerprint panels even if a preview fails. Test Word and PDF downloads,
   deletion and recycle bin restore on test templates.
6. Arrange secure disposal of the detached files with their owner. The older
   app cannot purge them when someone deletes a template. Never reattach them.

If the card fingerprint fails, restore the last version with working card
access. Verify that access before withdrawing the preview. If the preview
fails, keep the card control available.

On upgrade or after a library restore, let the app rebuild missing previews
from active originals. Repeat the checks with thumbnails on eligible cards.
