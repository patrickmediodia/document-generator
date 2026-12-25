"""Tests what a start mends after an older copy of the app changed a library."""

import pathlib

import documents
import pytest
import stores

_OTHER = documents.docx(documents.paragraph("{{b}}"))


def test_adds_the_hash_of_a_template_that_an_older_copy_added(
    data_directory: pathlib.Path,
) -> None:
    """Checks a template without a hash."""
    with stores.client(data_directory) as client:
        stores.upload(client)
        stores.upload(client, _OTHER)
        # The second upload's hash.
        stores.query(
            data_directory, "DELETE FROM template_hashes WHERE rowid=2"
        )
        assert client.get("/api/templates").status_code == 503

    with stores.client(data_directory) as client:
        listed = client.get("/api/templates")
        again = stores.upload(client, _OTHER)

    assert (listed.status_code, again.status_code) == (200, 200)
    assert not stores.unmatched(data_directory)


def test_removes_the_hash_of_a_template_that_an_older_copy_deleted(
    data_directory: pathlib.Path,
) -> None:
    """Checks a hash without a template."""
    with stores.client(data_directory) as client:
        stores.upload(client)
        stores.query(data_directory, "DELETE FROM templates")
        assert stores.upload(client).status_code == 503

    with stores.client(data_directory) as client:
        assert stores.upload(client).status_code == 201

    assert not stores.unmatched(data_directory)


@pytest.mark.skipif(
    not pathlib.Path("/proc/self/io").exists(), reason="counts reads on Linux"
)
def test_a_start_with_nothing_to_mend_reads_no_stored_file(
    data_directory: pathlib.Path,
) -> None:
    """Checks that five templates of 5 MB cost a start less than 1 MB."""
    stores.add_large_templates(data_directory)

    assert stores.bytes_read_by(data_directory, "prepare") < 1_000_000
