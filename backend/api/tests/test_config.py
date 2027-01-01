"""Checks which environment variables set what, and how odd values are read."""

import pathlib

import pydantic
import pytest

from app import config
from app import errors

_DEFAULT = pathlib.Path(config.__file__).resolve().parents[2] / "data"
_VARIABLES = (
    "DOCGEN_DATA_DIR",
    "DOCGEN_CONVERTER_FOLDERS",
    "DOCGEN_FRONTEND_DIR",
    "DOCGEN_BACKUP_DIR",
    "DOCGEN_LIBRARY_LIMIT_GB",
)
_GIGABYTE = 1024**3


@pytest.fixture(autouse=True)
def _no_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in _VARIABLES:
        monkeypatch.delenv(name, raising=False)


def _assert_defaults() -> None:
    settings = config.read_settings()
    assert settings.data_directory == _DEFAULT
    assert settings.converter_folders == ()
    assert config.read_frontend_directory() is None
    assert config.read_backup_directory() is None
    assert config.read_library_limit() == 50 * _GIGABYTE


@pytest.mark.parametrize(
    ("value", "directory"),
    [(None, None), ("", None), ("/copies", pathlib.Path("/copies"))],
)
def test_reads_the_backup_folder(
    monkeypatch: pytest.MonkeyPatch,
    value: str | None,
    directory: pathlib.Path | None,
) -> None:
    """Checks DOCGEN_BACKUP_DIR and that it has no default."""
    if value is not None:
        monkeypatch.setenv("DOCGEN_BACKUP_DIR", value)

    assert config.read_backup_directory() == directory


@pytest.mark.parametrize(
    "value",
    [" ", "~/x", "relative", ".", "null", "None", "a\nb", "caf\udce9"],
)
def test_takes_a_path_as_it_is(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    """Checks odd names, among them one that is not UTF-8."""
    for name in _VARIABLES[:4]:
        monkeypatch.setenv(name, value)

    settings = config.read_settings()

    assert settings.data_directory == pathlib.Path(value)
    assert settings.converter_folders == (pathlib.Path(value),)
    assert config.read_frontend_directory() == pathlib.Path(value)
    assert config.read_backup_directory() == pathlib.Path(value)


@pytest.mark.parametrize(
    "value", ['["/a","/b"]', "[]", '"/a"', "/a,/b", "/a;/b"]
)
def test_parts_converter_folders_only_as_path_is_parted(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    """Checks that nothing is read as JSON or parted at another sign."""
    monkeypatch.setenv("DOCGEN_CONVERTER_FOLDERS", value)

    assert config.read_settings().converter_folders == (pathlib.Path(value),)


@pytest.mark.parametrize(
    "name",
    [
        *(name.lower() for name in _VARIABLES),
        "data_directory",
        "converter_folders",
        "frontend_directory",
        "backup_directory",
        "library_limit_gb",
        "gigabytes",
        "library_limit_gigabytes",
        "DATA_DIRECTORY",
        "LIBRARY_LIMIT_GB",
    ],
)
def test_reads_no_other_variable(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    """Checks that only the exact names set anything."""
    monkeypatch.setenv(name, "7")

    _assert_defaults()


def test_built_settings_are_not_replaced_by_variables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks that code, as the tests do, can give a value by field name."""
    for name in _VARIABLES:
        monkeypatch.setenv(name, "/from-environment")

    settings = config.Settings(
        data_directory=pathlib.Path("/given"), converter_folders=()
    )

    assert settings.data_directory == pathlib.Path("/given")
    assert settings.converter_folders == ()


def test_reads_no_env_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path
) -> None:
    """Checks a file of variables in the working folder."""
    (tmp_path / ".env").write_text(
        "".join(f"{name}=7\n" for name in _VARIABLES)
    )
    monkeypatch.chdir(tmp_path)

    _assert_defaults()


@pytest.mark.parametrize(
    ("value", "gigabytes"),
    [("0" * 4299 + "5", 5), ("9" * 4300, 10**4300 - 1)],
    ids=["leading zeros", "longest number"],
)
def test_reads_a_limit_of_thousands_of_digits(
    monkeypatch: pytest.MonkeyPatch, value: str, gigabytes: int
) -> None:
    """Checks the longest numbers that are taken."""
    monkeypatch.setenv("DOCGEN_LIBRARY_LIMIT_GB", value)

    assert config.read_library_limit() == gigabytes * _GIGABYTE


@pytest.mark.parametrize(
    ("value", "shown"),
    [
        ("abc", "'abc'"),
        ("5\n", r"'5\n'"),
        ("\u0665", "'\u0665'"),
        ("caf\udce9", r"'caf\udce9'"),
        ("0" * 4300 + "5", "'" + "0" * 39),
        ("9" * 4301, "'" + "9" * 39),
    ],
    ids=["word", "newline", "arabic digit", "not UTF-8", "zeros", "too long"],
)
def test_says_why_a_limit_is_refused(
    monkeypatch: pytest.MonkeyPatch, value: str, shown: str
) -> None:
    """Checks the whole message, which shows the start of the value."""
    monkeypatch.setenv("DOCGEN_LIBRARY_LIMIT_GB", value)

    with pytest.raises(errors.StartError) as refused:
        config.read_library_limit()

    assert str(refused.value) == (
        "DOCGEN_LIBRARY_LIMIT_GB must be a whole number above 0, in"
        f" gigabytes, not {shown}. Nothing was changed. Correct it, or leave"
        " it unset for 50."
    )


@pytest.mark.parametrize(
    ("name", "invalid"),
    [
        ("DOCGEN_ACTIVE_FILLS", "0"),
        ("DOCGEN_APP_MEMORY_GIB", "4"),
        ("DOCGEN_WAITING_FILLS", "-1"),
        ("DOCGEN_FILL_WAIT_SECONDS", "0"),
        ("DOCGEN_FILL_WAIT_SECONDS", "11"),
        ("DOCGEN_BLANK_PDF_TRANSFERS", "0"),
        ("DOCGEN_BLANK_PDF_TRANSFERS", "5"),
        ("DOCGEN_SIGNED_IN_TRANSFERS", "0"),
        ("DOCGEN_SIGNED_IN_TRANSFERS_PER_PERSON", "0"),
        *(
            ("DOCGEN_ACTIVE_FILLS", text)
            for text in ["+1", " 1", "1.0", "1_0", "\uff11", "9" * 4301, "1\n"]
        ),
    ],
)
def test_refuses_invalid_capacity_at_startup(
    monkeypatch: pytest.MonkeyPatch, name: str, invalid: str
) -> None:
    """Checks that startup names the setting that needs correction."""
    monkeypatch.setenv(name, invalid)
    with pytest.raises(pydantic.ValidationError, match=name):
        config.read_settings()


@pytest.mark.parametrize("value", [None, ""])
def test_capacity_defaults(
    monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    """Checks unset and empty settings."""
    for name in (
        "DOCGEN_ACTIVE_FILLS",
        "DOCGEN_WAITING_FILLS",
        "DOCGEN_FILL_WAIT_SECONDS",
        "DOCGEN_BLANK_PDF_TRANSFERS",
        "DOCGEN_APP_MEMORY_GIB",
        "DOCGEN_SIGNED_IN_TRANSFERS",
        "DOCGEN_SIGNED_IN_TRANSFERS_PER_PERSON",
    ):
        if value is None:
            monkeypatch.delenv(name, raising=False)
        else:
            monkeypatch.setenv(name, value)
    settings = config.read_settings()
    assert settings.active_fills == 10
    assert settings.waiting_fills == 50
    assert settings.fill_wait_seconds == 10
    assert settings.blank_pdf_transfers == 4
    assert settings.app_memory_gib == 10
    assert settings.signed_in_transfers == 20
    assert settings.signed_in_transfers_per_person == 5


def test_capacity_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    """Checks independent capacity overrides at the lower bounds."""
    monkeypatch.setenv("DOCGEN_ACTIVE_FILLS", "1")
    monkeypatch.setenv("DOCGEN_WAITING_FILLS", "0")
    monkeypatch.setenv("DOCGEN_FILL_WAIT_SECONDS", "1")
    monkeypatch.setenv("DOCGEN_BLANK_PDF_TRANSFERS", "1")
    monkeypatch.setenv("DOCGEN_APP_MEMORY_GIB", "5")
    settings = config.read_settings()
    assert settings.active_fills == 1
    assert settings.waiting_fills == 0
    assert settings.fill_wait_seconds == 1
    assert settings.blank_pdf_transfers == 1
    assert settings.app_memory_gib == 5


def test_takes_capacity_above_the_defaults(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks that memory, fills and waiting places have no maximum."""
    monkeypatch.setenv("DOCGEN_APP_MEMORY_GIB", "11")
    monkeypatch.setenv("DOCGEN_ACTIVE_FILLS", "11")
    monkeypatch.setenv("DOCGEN_WAITING_FILLS", "51")

    settings = config.read_settings()

    assert settings.app_memory_gib == 11
    assert settings.active_fills == 11
    assert settings.waiting_fills == 51


def test_transfer_limits_have_no_maximum(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Checks that values far above the defaults are taken as written."""
    monkeypatch.setenv("DOCGEN_SIGNED_IN_TRANSFERS", "1000000")
    monkeypatch.setenv("DOCGEN_SIGNED_IN_TRANSFERS_PER_PERSON", "999999")

    assert config.read_transfer_limits() == (999999, 1000000)
