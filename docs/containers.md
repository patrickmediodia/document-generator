# Running in a container

[compose.yaml](../compose.yaml) builds and runs the app, locked down and only for
the computer it runs on. Run the commands below in the app's folder.

## Install

With Docker 28 or later, or Podman 5 with `docker-compose`, one command builds
and starts the app. Then open <http://127.0.0.1:8000>.

```sh
docker compose up --build --detach --wait
```

To use another port, set `DOCGEN_PORT`.

On Podman, start its socket with `systemctl --user enable --now podman.socket`,
then use `podman compose`. Without root, the app comes back after a reboot only
if `podman-restart.service` is enabled for your user and your user may run
services while logged out:

```sh
systemctl --user enable podman-restart.service
loginctl enable-linger
```

This was not tried with a reboot. If the app is not back after one, start it
with `podman compose start`.

## Stop, update and go back

- **Stop** with `docker compose stop`. An upload in progress can finish.
- **Update** by downloading the new version and running the install command, from
  any folder. Templates stay in a volume named `documents-generator_templates`.
  [Save a copy](#save) first.
- **Go back** by running the same command in the older version's folder. If the
  newer version changed the format of the library, the older app does not start
  and changes nothing. Then [restore](#restore) the copy that you saved before
  the update.
- **Remove** the app with `docker compose down`. Adding `--volumes` also deletes
  every template.

## Save

Choose a folder on **another disk** for the copies. The app's user, number 10001,
must own it. Create it once:

```sh
# Docker
sudo install -d -o 10001 -g 10001 -m 700 /path/to/backup
# Podman without root
podman unshare install -d -o 10001 -g 10001 -m 700 /path/to/backup
```

Then name it in `DOCGEN_BACKUP_DIR`, in your shell or in a `.env` file beside
`compose.yaml`, and save:

```sh
export DOCGEN_BACKUP_DIR=/path/to/backup
docker compose run --rm backup save
```

People can go on using the app. Each save adds a copy named by its time in UTC,
such as `20261225-090000`, and never changes an earlier one. A file that the
folder already has is not copied again, so later saves are quick.

`backup` uses the image that the app's start built. On a new computer, start the
app once before the first command.

**A copy is not encrypted** and holds every template, also those deleted since.
To drop deleted templates for good, save into a new folder and delete the old
one.

## Check

```sh
docker compose run --rm backup check                  # the newest copy
docker compose run --rm backup check 20261225-090000  # that copy
docker compose run --rm backup check library          # the library itself
```

`check` compares every file with its fingerprint and names the damaged ones.

- **A damaged file in the library:** upload the same file again, or delete its
  template. `save` makes no copy while a file that it needs is damaged.
- **A damaged file in the backup folder:** delete the named file from `files/`
  there, and save again while the library still has it. `save` does not read the
  files that are already there.

## Restore

```sh
docker compose stop app
docker compose run --rm backup restore 20261225-090000
docker compose start app
```

The library becomes what it was when the copy was saved. Templates added since
are deleted. A damaged copy, or one of a newer version, is refused and the
library stays as it was. It works also over a damaged library or one of a newer
version, and on a new computer. If it is interrupted, run it again.

Restoring a different library needs room for both until it ends.

## A full disk

The app starts on a full disk, lists and fills templates, and logs "The disk is
full". Uploading and deleting may fail until you make room. Read the log with
`docker compose logs app`.

`save` needs free room on the library's disk for a second copy of the database,
which holds the names and fields of the templates but not their files.

## When the app does not start

`docker compose logs app` says why. See
[the messages](templates.md#when-the-app-does-not-start).

## What is tested

| System | Tested |
| --- | --- |
| Linux with Docker | Every pull request, on Intel |
| Linux with Podman 5 and `docker-compose` | By hand, when the container changes |
| Windows and macOS with Docker Desktop | Not tested |

The restart after a reboot was not tried on any system.
