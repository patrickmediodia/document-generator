# Recover blank gallery PDFs

Keep the data directory private. Blank PDFs can contain private text and
pictures. Never serve the `gallery` folder directly. Use [save](containers.md#save)
for backups and the [emergency copy](containers.md#emergency-copy) if it fails.

## If preparation stalls

1. Check that a [converter](containers.md#on-a-smaller-computer) is running.
   Downloads take priority and can interrupt preparation. An interruption or
   outage leaves work for a later scan without spending a retry.
2. Check disk space. Allow up to 2 GiB for gallery files and staging, plus
   at least 1 GiB of free space. Each PDF can take up to 25 MiB.
3. Check for [storage conflicts](#storage-conflicts).
4. Allow time for a full scan. At startup the app checks all active uploads,
   including earlier ones. After a scan it waits up to 30 seconds or until an
   upload wakes it. A large library or busy converters can delay results.

After a failed conversion, the app waits at least 30 seconds before the first
retry and at least 5 minutes before the second. Three failures exhaust the
retries. Restarting preserves the count.

## Retry an exhausted template

Uploading the same file again reuses its ID. An edited file creates another
template. To retry the original after fixing the cause, follow these steps.

1. Open the template's form. Copy the UUID after `/templates/` in its address.
2. Stop the app and wait for any backup or restore to finish. For Compose, run
   `docker compose -f docker/compose.yaml stop app` in the app's folder.
3. Replace `TEMPLATE_ID` with that UUID and set these two shell variables.

```sh
id=TEMPLATE_ID
reset_retries='
import sys
import uuid

from app import config, errors
from app.library import gallery, library_use
from app.web import dependencies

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
        print(gallery.Gallery(store, directory).requeue(identifier))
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
docker compose -f docker/compose.yaml run --rm -T --entrypoint python backup -c "$reset_retries" "$id"
```

From source, run as the app user in `backend/api`. If you set
`DOCGEN_DATA_DIR`, export the same absolute path first.

```sh
uv run --locked python -c "$reset_retries" "$id"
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

If the previous build uses the same gallery, [roll back the download change](containers.md#roll-back-the-download-change)
and keep the gallery in place. Only detach the gallery for a version without
compatible gallery support.

1. Drain downloads and stop the app and converters. With Compose, run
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
   and converters. Check old and new uploads, recycle bin restore and Word and
   PDF downloads.
5. Arrange secure disposal of the detached files with their owner. The older
   app cannot purge them when someone deletes a template. Never reattach them.

On upgrade or after a library restore, let the app regenerate blank PDFs from
active originals.
