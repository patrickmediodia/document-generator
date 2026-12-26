"""Runs `save`, `check` and `restore` from the command line."""

# Python fixes the name of this module.
# pylint: disable=invalid-name

import argparse
from collections.abc import Callable
import datetime
import sys

from app import config
from app import errors
from app.backup import check
from app.backup import restore
from app.backup import save


def _counted(number: int, noun: str) -> str:
    ending = "" if number == 1 else "s"
    return f"{number} {noun}{ending}"


def _save(_: argparse.Namespace, write: Callable[[str], object]) -> int:
    saved = save.save(
        config.read_settings().data_directory,
        config.read_backup_directory(),
        datetime.datetime.now(datetime.UTC),
    )
    templates = _counted(saved.templates, "template")
    new_files = _counted(saved.new_files, "new file")
    write(f"Saved copy {saved.name}: {templates}, {new_files}.")
    return 0


def _check(
    arguments: argparse.Namespace, write: Callable[[str], object]
) -> int:
    data_directory = config.read_settings().data_directory
    if arguments.copy == "library":
        checked = check.library(data_directory)
        subject = "The library"
    else:
        checked = check.copy_named(
            config.read_backup_directory(), data_directory, arguments.copy
        )
        subject = f"Copy {checked.name}"
    if checked.damaged:
        files = "\n".join(checked.damaged)
        write(f"{subject} has missing or damaged files:\n{files}")
        return 1
    templates = _counted(checked.templates, "template")
    whole = "every file matches its fingerprint"
    write(f"{subject} is whole: {templates}, {whole}.")
    return 0


def _restore(
    arguments: argparse.Namespace, write: Callable[[str], object]
) -> int:
    restored = restore.restore(
        config.read_settings().data_directory,
        config.read_backup_directory(),
        arguments.copy,
    )
    templates = _counted(restored.templates, "template")
    replaced = (
        "The library that it replaced could not be read."
        if restored.replaced is None
        else "It replaced " + _counted(restored.replaced, "template") + "."
    )
    write(
        f"Restored copy {restored.name}: {templates}. {replaced} Start the app"
        " again."
    )
    if restored.uncleared:
        write(
            "Some files of the old library could not be removed. They only"
            " take room, and the next start tries to remove them:"
            f" {restored.uncleared}"
        )
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="backup",
        description="Saves, checks and restores copies of the library.",
    )
    commands = parser.add_subparsers(required=True, metavar="command")
    saving = commands.add_parser("save", help="add a copy, also while in use")
    saving.set_defaults(run=_save)
    checking = commands.add_parser("check", help="compare every file")
    checking.add_argument(
        "copy",
        nargs="?",
        help="a copy, or the word library; without it, the newest copy",
    )
    checking.set_defaults(run=_check)
    restoring = commands.add_parser(
        "restore", help="replace the library with a copy, with the app stopped"
    )
    restoring.add_argument("copy", help="the copy's name")
    restoring.set_defaults(run=_restore)
    return parser


def main(
    command_line: list[str], write: Callable[[str], object] | None = None
) -> int:
    """Runs one command.

    Args:
        command_line: The command and its arguments.
        write: Shows one message. Without it, messages go to standard output.

    Returns:
        Zero if it did what was asked, one otherwise.
    """
    write = write or (lambda message: sys.stdout.write(f"{message}\n"))
    arguments = _parser().parse_args(command_line)
    try:
        return int(arguments.run(arguments, write))
    except (errors.BackupError, errors.LockedError, errors.StartError) as error:
        write(str(error))
    except errors.DiskFullError:
        write("A disk is full. Make room, then try again.")
    except PermissionError as error:
        write(
            f"Not allowed: {error.filename}. In the container, the app's user"
            " (10001) must own the backup folder."
        )
    except (errors.StorageError, OSError) as error:
        write(f"It did not work: {error}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
