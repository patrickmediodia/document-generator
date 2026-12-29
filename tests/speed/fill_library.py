"""Fills a library with templates, inside the app's container.

Its arguments are how many templates the library gets, and how many files that
no template uses, as thousands of templates that expire at once leave behind.
Standard input is one Word file in Base64, of which each template gets its own.
"""

import base64
import datetime
import hashlib
import io
import sys
import uuid
import zipfile

from app import api_models
from app import config
from app.library import file_folder
from app.library import template_store
from app.library.database.sqlite import adapter as sqlite_adapter
from app.word import check
from app.word import results


def _renumbered(content: bytes, number: int) -> bytes:
    """Makes another file with the same document.

    Returns:
        The file with a number in its archive's comment.
    """
    changed = io.BytesIO(content)
    with zipfile.ZipFile(changed, "a") as package:
        package.comment = str(number).encode()
    return changed.getvalue()


def main() -> None:
    """Adds the templates and the unused files through the app's own code.

    Raises:
        TypeError: The app refuses the file.
    """
    templates, unused = map(int, sys.argv[1:])
    file = base64.b64decode(sys.stdin.read())
    found = check.examine(file)
    if not isinstance(found, results.Accepted):
        raise TypeError(found.message)
    directory = config.read_settings().data_directory
    files = file_folder.FileFolder(directory)
    database = sqlite_adapter.database(directory)
    store = template_store.TemplateStore(
        database, files, config.read_library_limit()
    )
    store.prepare()
    for number in range(templates):
        content = _renumbered(file, number)
        template = api_models.Template(
            id=uuid.uuid4(),
            may_delete=True,
            uploaded_by=None,
            name=f"Lease agreement {number}",
            uploaded_at=datetime.datetime.now(datetime.UTC),
            sha256=hashlib.sha256(content).hexdigest(),
            fields=found.fields,
            notices=found.notices,
        )
        store.add(template, content)
    for number in range(unused):
        content = f"unused {number}".encode()
        sha256 = hashlib.sha256(content).hexdigest()
        with database.change(sha256) as change:
            change.announce(len(content))
        files.write(sha256, content)
    print(templates, "templates,", unused, "unused files")


if __name__ == "__main__":
    main()
