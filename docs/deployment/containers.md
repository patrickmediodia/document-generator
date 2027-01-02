# Running in a container

[`docker/compose.yaml`](../../docker/compose.yaml) builds and runs the app, locked
down and only for the computer it runs on. Run the commands below in the app's
folder, the one that holds `docker/`.

**Keep sign-in off and the app private to this computer.** Starting with
this file alone gives anyone who can reach the app full access. See the
[sign-in restrictions](../security/authentication.md) before any trial.

**An older version has `compose.yaml` in its main folder.** In that folder,
leave out `-f docker/compose.yaml` from every command:
`docker compose stop app`, for example. Such a version also reads its `.env`
file beside its `compose.yaml`, in the main folder.

## Install

On Podman 5 with `docker-compose`, start the socket first with
`systemctl --user enable --now podman.socket`. Use `podman compose` in
place of `docker compose` throughout.

Run the [start command](../../README.md#start-the-app).

The first build downloads LibreOffice and fonts for the four
[PDF converters](../user-guide/pdf.md#what-runs). Allow a few minutes
and an internet connection. On a smaller computer,
[start fewer converters](#on-a-smaller-computer).

When the command makes the containers, Compose warns that a "mount of type
`volume` should not define `bind` option", several times. The warning is
harmless. It is about the option `z`, which lets
[SELinux](https://docs.docker.com/engine/storage/bind-mounts/#configure-the-selinux-label)
share each converter's folder with the app. Compose has it as
[an open fault](https://github.com/docker/compose/issues/14435).

To use another port, set `DOCGEN_PORT`.

On Podman, without root, the app comes back after a reboot only
if `podman-restart.service` is enabled for your user and your user may run
services while logged out:

```sh
systemctl --user enable podman-restart.service
loginctl enable-linger
```

This was not tried with a reboot. If the app is not back after one, start it
with `podman compose -f docker/compose.yaml start`.

To change the [library limit](../user-guide/templates.md#room-for-templates), put a line such as
`DOCGEN_LIBRARY_LIMIT_GB=200`, with a whole number, into a file named `.env`
in `docker/`, beside `compose.yaml`, then run the install command again.
**Compose does not read a `.env` file in the app's main folder, and gives no
warning:** every setting in it goes back to its default, and the limit to 50 GB.
A value that is set only in a shell is lost with it: the next `up` from another
shell goes back to the default.

The volume has no size limit of its own: it fills the disk that holds the data
of Docker or Podman, usually the system disk. To use another disk, move that
data with Docker's
[`data-root`](https://docs.docker.com/engine/daemon/#daemon-data-directory) or
Podman's `graphroot`.

### Set the download and preview limits

Run one app process. Word and PDF saves share the fill queue. Each request
takes a place before its answers arrive and releases it before conversion or
delivery. Active fills plus waiting places give 60 places by default. The
10-second worker deadline stays the same when you change the queue wait.

| Setting in `docker/.env` | Unit | Range | Default |
| --- | --- | --- | --- |
| `DOCGEN_ACTIVE_FILLS` | Simultaneous fills | 1 or more | 10 |
| `DOCGEN_WAITING_FILLS` | Extra places | 0 or more | 50 |
| `DOCGEN_FILL_WAIT_SECONDS` | Seconds waiting for a fill | 1–10 | 10 |
| `DOCGEN_BLANK_PDF_TRANSFERS` | Stored PDF and PNG responses in flight | 1–4 | 4 |
| `DOCGEN_APP_MEMORY_GIB` | GiB for both memory and memory plus swap | 5 or more | 10 |
| `DOCGEN_SIGNED_IN_TRANSFERS` | Signed-in transfers of each kind | 1 or more | 20 |
| `DOCGEN_SIGNED_IN_TRANSFERS_PER_PERSON` | The same for one person | 1 or more | 5 |

The app container's `pids_limit`, 128 in
[compose.yaml](../../docker/compose.yaml), also limits how many fills can run.
Raise it when you raise `DOCGEN_ACTIVE_FILLS`.

Values above the defaults were not measured. To estimate the memory for the
largest files, add 1.5 GiB, 0.5 GiB for each fill and 0.07 GiB for each place
in `DOCGEN_SIGNED_IN_TRANSFERS`, then divide by 0.8. Leave room for the
converters and the system. Have about as many processor cores as fills that run
at once, or they may run out of time. More waiting places help only if the
fills can serve them within 10 seconds.

`DOCGEN_BLANK_PDF_TRANSFERS` applies only with sign-in off. Each stored PDF,
PDF range or thumbnail uses one of these transfers until sending ends. All
templates share this limit. Display checks and saves use none.

The two `DOCGEN_SIGNED_IN_` settings apply only with sign-in on. Each sets the
limit of two separate pools:

- **Downloads.** Each Word or PDF save uses one place until its file is sent.
- **Stored files.** Each stored PDF, PDF range or thumbnail uses one place
  until sending ends. Display checks take a place too.

A full pool never affects the other, and all of a person's sessions count
together. The personal limit may not be above the overall one, or the app does
not start. A full queue or a full pool gives 503 `server_busy` for the next
request of that kind.

With sign-in on, the default limits in full use need an estimated 9.9 GiB by
the formula above, within the default 10 GiB. This was not measured. With
5 GiB and four fills, set `DOCGEN_SIGNED_IN_TRANSFERS=7`. The app does not
check this. If you set `DOCGEN_SIGNED_IN_TRANSFERS` below 5, lower
`DOCGEN_SIGNED_IN_TRANSFERS_PER_PERSON` too, or the app does not start. Above
about 40 transfers, other requests can slow down. All open connections together
must stay below 400, or every request is refused. A signed-in download uses
two.

1. Save the previous settings. Use whole numbers, one per line, such as
   `DOCGEN_ACTIVE_FILLS=4`. Empty and unset values use the defaults.
2. Check the limits with `docker compose -f docker/compose.yaml config`.
   Compose may reject malformed memory values before the app starts. For
   other invalid limits, correct the setting named at startup.
3. Let requests finish, then repeat the start command to recreate the app.
   A restart alone keeps the old environment.

To [roll back the download change](#roll-back-the-download-change), use the
saved settings. The earlier capacity baseline pairs four active fills
with 5 GiB. Compare it with ten at 10 GiB before adopting the higher capacity.
Check peak memory and worker timeouts under your workload. Other combinations
may run out of memory or CPU.

### On a smaller computer

Allow for the host as well as the containers. At the default ceiling the app
can use 10 GiB and each converter 1 GiB, up to 12 GiB with two converters or
14 GiB with four. These limits reserve no memory.

Two converters are enough for a few people. Name what to start, each time:

```sh
docker compose -f docker/compose.yaml up --build --detach --wait app converter-1 converter-2
```

Converters that an earlier command started keep running. Stop them once:

```sh
docker compose -f docker/compose.yaml stop converter-3 converter-4
```

For more than four, add an entry and its volume in
[`docker/compose.yaml`](../../docker/compose.yaml), with `z` on both of its mounts
as on the other four, add its folder to
`DOCGEN_CONVERTER_FOLDERS` there, and make that folder in
[`app.Dockerfile`](../../docker/app.Dockerfile).

With three or more, one template uses at most two converters at once. With two,
it uses one, so another template never waits behind it.

### Without converters

If the converters cannot be built, for example without a connection to Debian,
start the app alone. You can still open forms, download Word files and
read current thumbnails and [stored previews](../user-guide/using.md#preview-a-template).

```sh
docker compose -f docker/compose.yaml up --build --detach --wait app
```

The app starts without waiting for a converter. A converter must connect
before the app can prepare new previews or make filled PDF downloads.

## Stop, update and go back

- **Stop** with `docker compose -f docker/compose.yaml stop`. An upload in
  progress can finish.
- **Update** as [described below](#update).
- **Go back** as [described below](#go-back).
- **Remove** the app with `docker compose -f docker/compose.yaml down`. Adding
  `--volumes` also deletes every template.

## Update

Update at least monthly for LibreOffice security fixes. The project refreshes
[the converter image](../../docker/converter.Dockerfile) each month.
For an app run [from source](#from-source), follow the source steps instead.

1. [Save a copy](#save) of the templates, in the old version's folder. If
   `compose.yaml` is in its main folder, leave out `-f docker/compose.yaml`. A
   version from before `save` cannot save: the first time, run
   `docker compose -f docker/compose.yaml build app` in the new version's
   folder, after steps 2 and 3, and save from there.
2. Download the new version into a **new, empty folder**. Over the files of an
   old version, a `.dockerignore` left in the main folder would break the build.
3. If the old version's folder has a `.env` file, copy it to `docker/.env` in
   the new one. The file is in `docker/`, or in the main folder of a version
   that has `compose.yaml` there. Write the backup folder in it as a full path.
4. Let downloads finish, then stop the old app and converters.
5. Run the install command in the new folder for the app and converters.
6. Reload open tabs. Check both [fingerprint panels](../user-guide/using.md#compare-files)
   on a known template, including when its preview fails. Some updates
   [make every preview again](gallery.md#after-an-update).

If you update a folder in place instead, as with `git pull`, move a `.env` file
from the main folder into `docker/` before the install command. Compose silently ignores
a file left in the main folder, so the library's limit, the port and the backup folder
go back to their defaults.

Templates stay, in a volume named `documents-generator_templates`, whichever
folder you start from. A new version may change how the library is stored. The
older version may then not open it any more: to go back, you need the copy that
you saved before the update. Check the
[library formats](#library-formats) before you switch versions.

## Library formats

The current format is 4, as in version 0.1.0. The database and
backup formats stay the same. The app keeps [private gallery files](gallery.md#storage-conflicts)
beside the database. For format 3, follow the
[upgrade steps](#a-library-from-before-version-010).

Formats 1 and 2, of test versions of the app, are not upgraded. The files were
inside the database, and no library with real templates is in either. Before
updating from one, stop the app and keep a copy of its directory. Then start with
an empty directory and upload the templates again. To go back to such a version,
start it with the old directory.

The app refuses volumes from test versions.
**`docker compose -f docker/compose.yaml down --volumes` deletes every template.**

### From source

Before updating, stop the app and save a copy from `backend/api/`.
Use a private backup folder on another disk that your user can write to.
For [save](#save), [check](#check) and [restore](#restore), replace
`docker compose -f docker/compose.yaml run --rm backup` with
`uv run --locked python -m app.backup`. Set `DOCGEN_BACKUP_DIR` each time.

```sh
DOCGEN_BACKUP_DIR=/path/to/backup uv run --locked python -m app.backup save
```

For the previous PDF-only build or any older build without thumbnail
support, [detach the gallery](gallery.md#roll-back) before starting it.
For compatible builds, follow [Roll back the download change](#roll-back-the-download-change).
To go back to 0.1.0, start that version. It keeps
later templates too. If the format changed, stop the app, save the
current library and restore the pre-update copy **before starting the
older version**. A restore deletes later templates. Use the name printed
by `save` before the update.

```sh
DOCGEN_BACKUP_DIR=/path/to/backup uv run --locked python -m app.backup restore 20261225-090000
```

## Go back

For the previous PDF-only build or any older build without thumbnail
support, [detach the gallery](gallery.md#roll-back)
before either step. For compatible builds, follow
[Roll back the download change](#roll-back-the-download-change).
To go back from this version to 0.1.0, run only step 2: it opens the library,
with every template. That keeps every template between any two versions that
store the library alike. If the older version then does not start, or cannot
open a template, it changes nothing: do both steps.

Where the newer version changed how the library is stored, to go back means to
put back the copy that you saved before the update, **and only then start the
older version**. The restore deletes templates that were added since that copy.
Step 1 saves them in a copy of their own.

1. In the **newer** version's folder, which has these commands:

   ```sh
   docker compose -f docker/compose.yaml build app
   docker compose -f docker/compose.yaml stop app
   docker compose -f docker/compose.yaml run --rm backup save
   docker compose -f docker/compose.yaml run --rm backup restore 20261225-090000
   ```

   In the last command, put the name of the copy from before the update, not of
   the one that `save` just made. If `DOCGEN_BACKUP_DIR` is in a `.env` file,
   the folder that you run these in needs that file too, in `docker/`.

   Both versions give their image the same name, so `build` first makes sure
   that `backup` is the newer one, also if you already started the older one.

2. In the **older** version's folder, run the install command **of its own
   guide**. For a version without converters, add `--remove-orphans`
   to remove their containers without changing data. A version
   with `compose.yaml` in its main folder reads `.env` there, not in `docker/`:
   move the file back, or its settings are lost.

If `restore` in step 1 refuses the older copy, because the format changed, and
the older folder's guide has these commands too, build the app and `restore` in
the older folder, as that guide writes the commands, before its install command.

Going back to a version that makes previews another way also
[makes every preview again](gallery.md#after-an-update).

To return to the newer version, run its install command in its folder.

## Roll back the download change

For source and Compose, keep sharing off. If the target cannot purge both
PDFs and PNGs, [detach the gallery](gallery.md#roll-back) first. Only builds
with compatible gallery support can keep the private files, keys and retry
records in place. For the same library format, no data restore is needed.

1. Revert integrations that depend on the new download or preview API.
2. Let active requests finish, then stop the app and converters.
3. Restore the previous settings, including any shell overrides. With Compose,
   use the previous Compose file and saved `docker/.env`. The earlier build
   does not start with more than 10 in `DOCGEN_ACTIVE_FILLS`, 50 in
   `DOCGEN_WAITING_FILLS` or 10 in `DOCGEN_APP_MEMORY_GIB`, so lower them if
   you raised them. Show the values that Compose uses with
   `docker compose -f docker/compose.yaml config`, which does not check them.
4. Switch the page, API, converters and external clients back together.
   Start them with the previous version’s instructions.
5. Reload open tabs and check existing templates and direct form links.
6. Save both Word and PDF files and check their contents.

## Save

Choose a folder on **another disk** for the copies. The app's user, number 10001,
must own it. Create it once:

```sh
# Docker
sudo install -d -o 10001 -g 10001 -m 700 /path/to/backup
# Podman without root
podman unshare install -d -o 10001 -g 10001 -m 700 /path/to/backup
```

Then name it in `DOCGEN_BACKUP_DIR` with its full path, in your shell or in
`docker/.env`, and save:

```sh
export DOCGEN_BACKUP_DIR=/path/to/backup
docker compose -f docker/compose.yaml run --rm backup save
```

People can go on using the app. Each save adds a copy named by its time in UTC,
such as `20261225-090000`, and never changes an earlier one. A file that the
folder already has is not copied again, so later saves are quick.

`backup` uses the image that the app's start built. On a new computer, start the
app once before the first command. It starts nothing else: not the app, and no
converter, which may all keep running. It can use up to 256 MB of memory beside
them.

```text
$ docker compose -f docker/compose.yaml run --rm backup save
Saved copy 20261225-090000: 12 templates, 12 new files.
```

**A copy is not encrypted** and holds every template, also those deleted since.
To drop deleted templates for good, save into a new folder and delete the old
one.

## Check

```sh
docker compose -f docker/compose.yaml run --rm backup check                  # the newest copy
docker compose -f docker/compose.yaml run --rm backup check 20261225-090000  # that copy
docker compose -f docker/compose.yaml run --rm backup check library          # the library itself
```

`check` compares every file with its fingerprint and names the damaged ones.

- **A damaged file or an unreadable template in the library:** see
  [when save makes no copy](#when-save-makes-no-copy).
- **A damaged file in the backup folder:** delete the named file from `files/`
  there, and save again while the library still has it. `save` does not read the
  files that are already there.

## Restore

**A restore deletes every template that was added since the copy was saved.**
Save the present library first, so that the restore can be undone:

```sh
docker compose -f docker/compose.yaml stop app
docker compose -f docker/compose.yaml run --rm backup save
docker compose -f docker/compose.yaml run --rm backup restore 20261225-090000
docker compose -f docker/compose.yaml start app
```

`restore` says how many templates it replaced. To undo it, restore the copy that
`save` just made. The converters can keep running throughout.

```text
$ docker compose -f docker/compose.yaml run --rm backup restore 20261225-090000
Restored copy 20261225-090000: 12 templates. It replaced 14 templates. Start the app again.
```

### Emergency copy

**If `save` makes no copy,** because the present library is damaged, keep the
library as it is before you restore. With the app stopped, this copies the
database, its recovery files and all uploads into a new folder named by the
time. Use these exclusions even after rollback. Keep any
[conflicting files](gallery.md#storage-conflicts) safe separately. If the
command fails, keep the app stopped and resolve the error before restoring.

```sh
docker compose -f docker/compose.yaml stop app
docker compose -f docker/compose.yaml run --rm --entrypoint python backup -c '
import shutil
import sys

def exclude(path, names):
    gallery = {"gallery", "gallery.owner", "gallery.key", "gallery.key.part", "gallery.retired"}
    return gallery if path == "/data" else set()

shutil.copytree("/data", sys.argv[1], symlinks=True, ignore=exclude)
' "/backup/library-$(date +%Y%m%d-%H%M%S)"
```

From source, run the same Python code with `python -c` as the app user.
Replace both `/data` paths with the absolute data directory and `/backup`
with your private backup folder. If `files` is a link, copy its target
separately while the app is stopped. The command preserves only the link.

`restore` cannot use that folder, but each uploaded file is in it, under
`files/`, named by its fingerprint and without an ending. To upload one again,
copy it to a name that ends in `.docx`. The folder holds private documents and, like the rest of the
backup folder, belongs to the app's user: open or delete it with `sudo`, or with
`podman unshare` on Podman without root. Delete it when you no longer need it.

### Restore limits and interruptions

A damaged copy, or one of a newer version, is refused and the library stays as it
was.

`DOCGEN_LIBRARY_LIMIT_GB` does not limit a restore. A restored library that is
over it starts, lists, fills and deletes as usual, and refuses new files until
enough is deleted or the limit is raised.

A restore works also over a damaged library or one of a newer version, and
on a new computer. If it fails or is interrupted, the library is the old one or
the restored one, never a mix: run it again. If you start the app instead, the
start removes what the restore had put in, or what it had replaced. If you put
in yet another database by hand first, the start removes only files that the
restore had put in, which the backup folder still has. A restore needs room for
both databases, and for the files that the library lacks, until it ends.

## When restore cannot apply a journal

A change that was interrupted leaves a journal beside the database, which
`restore` never deletes while SQLite cannot apply it. If a disk is full, make
room and restore again. If it stays, for a failing disk or a missing permission,
keep the library as it is with the [emergency copy](#emergency-copy), which reports
what it cannot read and copies the rest. Then rename the journal and its
database, so that the two stay together and may still be repaired, and restore
again. This is for the journal that ends in `-journal`. If `restore` named one
that ends in `-wal`, write that in both places.

```sh
docker compose -f docker/compose.yaml run --rm --entrypoint mv backup /data/templates.sqlite3-journal /data/kept.sqlite3-journal
docker compose -f docker/compose.yaml run --rm --entrypoint mv backup /data/templates.sqlite3 /data/kept.sqlite3
```

Both files can hold names and fields of templates. Delete them when you no longer
need them:

```sh
docker compose -f docker/compose.yaml run --rm --entrypoint rm backup /data/kept.sqlite3-journal /data/kept.sqlite3
```

## When save makes no copy

`save` makes only copies that can be restored. It says what stands in the way.

- **A template that cannot be read:** `save` and `check library` name its row and
  ID. **Delete nothing yet.** A newer version of the app may have made it, and
  can still read it: if you went back from one, run the install command in its
  folder again. If no newer version made it, keep the library as it is, with the
  [emergency copy](#emergency-copy), then [restore](#restore) an earlier copy that
  has the template. Without such a copy, delete it by its ID, also from the
  recycle bin, and upload its file again:

  ```sh
  curl -X DELETE http://127.0.0.1:8000/api/templates/TEMPLATE_ID
  curl -X DELETE http://127.0.0.1:8000/api/recycle-bin/TEMPLATE_ID
  ```

- **A damaged file:** upload the same file again, or delete its template for
  good.
- **A damaged database:** see [below](#a-damaged-database).
- **A full disk:** make room on the disk that it names.

## A damaged database

A failing disk can damage the database while the Word files are whole. The app
then opens what can be read, removes no file and logs "the library's database is
damaged". Files of templates that you delete for good stay too. It notices this
only when there is something to clean up, so check now and then with
`check library`, which always looks.

Stop the app and keep the library as it is, with the
[emergency copy](#emergency-copy). Then [restore](#restore) an earlier copy, and
upload the files that were added since from the folder that you kept.

Without an earlier copy, begin an empty library and upload every file again from
the folder that you kept. With the app still stopped, this puts the damaged
library aside. Start the app afterwards:

```sh
docker compose -f docker/compose.yaml run --rm --entrypoint mv backup /data/templates.sqlite3 /data/damaged.sqlite3
docker compose -f docker/compose.yaml run --rm --entrypoint mv backup /data/files /data/damaged-files
```

Both take room until you delete them, once every template is back.

## A full disk

When the [disk limit](../user-guide/templates.md#room-for-templates) blocks uploads, startup logs "The
disk is full, or almost full". It starts also if the disk cannot take one more
file, and lists and fills templates. Deleting may fail there
until you make room. Read the log with `docker compose -f docker/compose.yaml logs app`.

`save` needs free room on the library's disk for a second copy of the database,
which holds the names and fields of the templates but not their files.

## A library from before version 0.1.0

The app does not start with such a library, and changes nothing. Run the install
command of version 0.1.0 once, which upgrades the library, then that of this
version.

A copy from before 0.1.0 is restored with version 0.1.0 too. Restoring it
replaces the library, so do that only to get that copy back. Then start version
0.1.0 and save again.

## When the app does not start

Read `docker compose -f docker/compose.yaml logs app`.

The message says what to do. A refused start changes no template or file. A
library that can be read is opened also on a full disk.

| Reason | What to do |
| --- | --- |
| `DOCGEN_LIBRARY_LIMIT_GB` is not a whole number above 0 | Correct it, or leave it unset |
| The library cannot be opened | Check that the app can read and write it and that its disk has room, or [restore](#restore) a saved copy |
| The database belongs to something else | Choose an empty directory, or a new volume for the container |
| Another copy of the app holds the library | Stop it, or wait |
| `files` is not a folder | Move it away, and put the library's folder there |
| Files without a database, or a database with templates without files | Put back what is missing, or connect the disk that holds the files |
| A newer version of the app wrote the library | Start that version |
| The library was made before version 0.1.0 | [Upgrade with version 0.1.0](#a-library-from-before-version-010) |
| A test version of the app made the library | Choose an empty directory and upload the templates again |
| SQLite cannot flush folders, as in some systems' own Python | Use the Python that uv installs, or the app's container |

## What is tested

| System | Tested |
| --- | --- |
| Linux with Docker, without SELinux | Every pull request, on Intel |
| Linux with Docker and SELinux enforcing | By hand, on x86-64: Fedora 42, Docker 29.4.2, Compose 5.1.2 |
| Linux with Podman 5 and `docker-compose` | By hand, when the container changes. With SELinux enforcing: Fedora 42, rootless Podman 5.8.2, on x86-64 |
| Windows and macOS with Docker Desktop | Not tested |

CI has no SELinux, so only a computer with it shows what SELinux keeps out.

The restart after a reboot was not tried on any system.
