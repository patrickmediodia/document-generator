"""Time stopped-library reconciliation near the storage limit with padded blanks."""

import asyncio
import time
import uuid

from app import config
from app.library import gallery, gallery_files, gallery_generation
from app.library.database import gallery_queue
from app.web import dependencies

settings = config.read_settings()
directory = settings.data_directory
store = dependencies.get_store(settings, config.read_library_limit())
worker = gallery.Gallery(store, directory)
generation = gallery_generation.generation(directory)
records = list((directory / "gallery").glob("*.pdf"))
assert len(records) == 81
with gallery_files.opened(directory) as folder:
    for record in records:
        key = uuid.UUID(record.stem)
        with store.database.reading() as session:
            version = gallery_queue.current(session, key)
        pdf = worker.read(key)
        assert pdf and version
        gallery_files.stage(
            folder, generation, version, pdf.ljust(24 * 1024**2)
        )
        gallery_files.publish(folder, version)


async def unexpected(*args: object) -> bytes:
    raise AssertionError("unexpected render")


for spare in [False, True, True]:
    start = time.monotonic()
    assert (
        asyncio.run(worker.run_once(unexpected, lambda _, free=spare: free))
        == 0
    )
    assert not list((directory / "gallery").glob("*.lease"))
    assert len(list((directory / "gallery").glob("*.pdf"))) == 81
    print(
        "81 authenticated padded records, 1944 MiB, spare",
        spare,
        "ms",
        round((time.monotonic() - start) * 1000, 1),
    )
