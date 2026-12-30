"""Exercise the API generation command in isolated copies of its inputs."""

import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[3]
OUTPUTS = (
    pathlib.Path("backend/api/app/api_models.py"),
    pathlib.Path("backend/api/app/shared_models.py"),
    pathlib.Path("frontend/src/api"),
)


@pytest.fixture(name="api_project")
def _api_project(tmp_path: pathlib.Path) -> pathlib.Path:
    """Build an isolated project with the installed development dependencies.

    Returns:
        The isolated project root.
    """
    for name in (
        "openapi.yaml",
        "scripts/ci/generate_api.py",
        "scripts/ci/split_models.py",
        "scripts/api-model-header.txt",
        "frontend/openapi/redocly.yaml",
        "frontend/openapi/openapi-ts.config.ts",
        "frontend/package.json",
        "backend/pyproject.toml",
    ):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    for output in OUTPUTS:
        (tmp_path / output).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / "frontend/node_modules").symlink_to(
        ROOT / "frontend/node_modules", target_is_directory=True
    )
    return tmp_path


def _run(project: pathlib.Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run the generation interface and capture its result.

    Returns:
        The completed process.
    """
    return subprocess.run(
        [sys.executable, "scripts/ci/generate_api.py", *args],
        cwd=project,
        capture_output=True,
        text=True,
        check=False,
    )


def test_missing_outputs(api_project: pathlib.Path) -> None:
    """Checking missing outputs fails without creating them."""
    result = _run(api_project, "--check")
    assert result.returncode != 0
    for output in OUTPUTS:
        assert not (api_project / output).exists()
        assert str(output) in result.stderr


def _contents(project: pathlib.Path) -> dict[str, bytes]:
    """Read every generated file.

    Returns:
        The bytes of each file by its path in the project.
    """
    *models, client = OUTPUTS
    files = [
        *(project / model for model in models),
        *(project / client).rglob("*"),
    ]
    return {
        file.relative_to(project).as_posix(): file.read_bytes()
        for file in files
        if file.is_file()
    }


def test_repeat_and_detect_stale_outputs(api_project: pathlib.Path) -> None:
    """Generation is reproducible and checking preserves stale files."""
    result = _run(api_project)
    assert result.returncode == 0, result.stderr
    expected = _contents(api_project)
    assert "backend/api/app/shared_models.py" in expected
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
from app import api_models, shared_models

shared = {
    name: model for name, model in vars(shared_models).items()
    if name.isidentifier() and isinstance(model, type)
    and model.__module__ == shared_models.__name__
}
assert {"ErrorCode", "TemplateName", "Notice", "TemplateField"} <= shared.keys()
for name, model in shared.items():
    assert getattr(api_models, name) is model, name
""",
        ],
        cwd=api_project / "backend/api",
        check=True,
    )
    result = _run(api_project)
    assert result.returncode == 0, result.stderr
    assert expected == _contents(api_project)
    assert _run(api_project, "--check").returncode == 0
    *models, client = OUTPUTS
    stale = [*models, client / "types.gen.ts"]
    for output in stale:
        (api_project / output).write_text("stale", encoding="utf-8")
    result = _run(api_project, "--check")
    assert result.returncode != 0
    for output in OUTPUTS:
        assert str(output) in result.stderr
    for output in stale:
        assert (api_project / output).read_text(encoding="utf-8") == "stale"


@pytest.mark.parametrize("name", ["left-over.ts", "core/left-over.ts"])
def test_detect_and_remove_files_no_longer_generated(
    api_project: pathlib.Path, name: str
) -> None:
    """A file that the generator does not write fails the check."""
    assert _run(api_project).returncode == 0
    left_over = api_project / OUTPUTS[-1] / name
    left_over.write_text("stale", encoding="utf-8")
    assert _run(api_project, "--check").returncode != 0
    assert left_over.exists()
    assert _run(api_project).returncode == 0
    assert not left_over.exists()


@pytest.mark.parametrize(
    ("old", "invalid", "diagnostic"),
    [
        (
            "title: Backend API",
            "title: 42",
            "Expected type `string`",
        ),
        (
            "#/components/schemas/HealthResponse",
            "#/components/schemas/Missing",
            "Can't resolve $ref",
        ),
        (
            "#/components/schemas/HealthResponse",
            "https://example.invalid/schema.yaml",
            "Only references within openapi.yaml",
        ),
    ],
)
def test_reject_invalid_spec(
    api_project: pathlib.Path, old: str, invalid: str, diagnostic: str
) -> None:
    """Invalid structure and unresolved references fail before publication."""
    spec = api_project / "openapi.yaml"
    spec.write_text(
        spec.read_text(encoding="utf-8").replace(old, invalid), encoding="utf-8"
    )
    result = _run(api_project)
    assert result.returncode != 0
    assert diagnostic in result.stderr, result.stderr
    for output in OUTPUTS:
        assert not (api_project / output).exists()


def test_reject_unsupported_output(api_project: pathlib.Path) -> None:
    """Refuse new top-level constructs before publishing either half."""
    header = api_project / "scripts/api-model-header.txt"
    with header.open("a", encoding="utf-8") as stream:
        stream.write("\nEXTRA = 1\n")
    result = _run(api_project)
    assert result.returncode != 0
    assert "Unsupported generated" in result.stderr
    for output in OUTPUTS:
        assert not (api_project / output).exists()
