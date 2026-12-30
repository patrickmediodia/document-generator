# Recover blank gallery PDFs

Keep the data directory private. A blank PDF can still contain private text and
pictures. Never serve the `gallery` folder directly or include it or
`gallery.key` in a library backup.

## If preparation stalls

1. Check that a [converter](containers.md#on-a-smaller-computer) is running.
   Downloads take priority. With one converter, a download can stop a blank
   conversion. An interruption or outage leaves work for a later scan.
2. Check disk space. Allow up to 2 GiB for gallery files and staging, plus
   at least 1 GiB of free space. Each PDF can take up to 25 MiB.
3. Wait for an idle scan. The app checks after uploads and every 30 seconds.
   After a failed conversion it retries after 30 seconds and then 5 minutes.
   Restarting preserves the failure count.

## Retry an exhausted template

After fixing the cause, upload a new version or reset the failed version.
For a source installation, stop the app and run this from `backend` as the
app user with its original `DOCGEN_DATA_DIR`. Replace `TEMPLATE_ID` with the
active template's UUID.

```sh
uv run --locked --directory api python - TEMPLATE_ID <<'PY'
import sys
import uuid

from app import config
from app.library import gallery, library_use
from app.web import dependencies

identifier = uuid.UUID(sys.argv[1])
settings = config.read_settings()
with library_use.alone(settings.data_directory):
    store = dependencies.get_store(settings, config.read_library_limit())
    gallery.Gallery(store, settings.data_directory).requeue(identifier)
PY
```

Restart the app. The next scan with a connected converter can retry the file.

## Roll back

1. Drain downloads and stop the app and converters.
2. Detach only the `gallery` folder inside the data directory. Leave the
   database, original files and key in place.
3. Restore the previous matching app and converter images.
4. Check old and new uploads, recycle bin restore and Word and PDF downloads.

After a library restore, let the app regenerate PDFs from active originals.
