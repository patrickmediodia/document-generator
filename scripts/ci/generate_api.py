"""Regenerate committed API definitions or check for drift."""

import argparse
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

import yaml
from yaml import nodes

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODELS = pathlib.Path("backend/api/app/api_models.py")
CLIENT = pathlib.Path("frontend/src/api")


def _validate_references(node: nodes.Node, seen: set[int]) -> None:
    """Require references within the single contract file.

    Raises:
        ValueError: The specification contains an external reference.
    """
    if id(node) in seen:
        return
    seen.add(id(node))
    if isinstance(node, nodes.MappingNode):
        for key, value in node.value:
            if (
                isinstance(key, nodes.ScalarNode)
                and key.value in ("$ref", "$dynamicRef", "$recursiveRef")
                and (
                    not isinstance(value, nodes.ScalarNode)
                    or not value.value.startswith("#")
                )
            ):
                raise ValueError(
                    "Only references within openapi.yaml are supported"
                )
            _validate_references(value, seen)
    elif isinstance(node, nodes.SequenceNode):
        for value in node.value:
            _validate_references(value, seen)


def _validate_specification() -> None:
    """Require a specification that refers to nothing outside itself.

    Raises:
        ValueError: The specification is empty or refers outside itself.
    """
    document = yaml.compose((ROOT / "openapi.yaml").read_text(encoding="utf-8"))
    if document is None:
        raise ValueError("openapi.yaml is empty")
    _validate_references(document, set())


def _remove_template_directive(path: pathlib.Path, directive: bytes) -> None:
    """Remove one standalone ESLint directive from a Hey API template.

    Raises:
        ValueError: The expected directive is missing or repeated.
    """
    directive += b"\n"
    lines = path.read_bytes().splitlines(keepends=True)
    if lines.count(directive) != 1:
        raise ValueError(
            f"Review the Hey API template for {path}. "
            "Expected exactly one matching ESLint directive."
        )
    lines.remove(directive)
    path.write_bytes(b"".join(lines))


def _generate_client(client: pathlib.Path) -> None:
    """Validate the specification and generate the frontend's client."""
    frontend = ROOT / "frontend"
    tools = frontend / "node_modules/.bin"
    subprocess.run(
        [
            str(tools / "redocly"),
            "lint",
            "openapi.yaml",
            "--config",
            str(frontend / "openapi" / "redocly.yaml"),
        ],
        cwd=ROOT,
        # Redocly reports its use unless it is told not to.
        env={**os.environ, "REDOCLY_TELEMETRY": "off"},
        # It prints what is wrong with the specification to its output.
        stdout=sys.stderr,
        check=True,
    )
    subprocess.run(
        [
            str(tools / "openapi-ts"),
            "--file",
            str(frontend / "openapi" / "openapi-ts.config.ts"),
            "--no-log-file",
        ],
        cwd=ROOT,
        env={**os.environ, "API_CLIENT_OUTPUT": str(client)},
        check=True,
    )
    _remove_template_directive(
        client / "client/types.gen.ts",
        b"  // eslint-disable-next-line @typescript-eslint/no-unused-vars",
    )
    _remove_template_directive(
        client / "core/types.gen.ts",
        b"// eslint-disable-next-line @typescript-eslint/no-empty-object-type",
    )
    subprocess.run(
        [
            str(tools / "prettier"),
            "--config",
            str(frontend / "package.json"),
            "--write",
            str(client),
        ],
        cwd=ROOT,
        check=True,
    )


def _generate_models(models: pathlib.Path) -> None:
    """Generate the backend's models, sorted and formatted."""
    subprocess.run(
        [
            sys.executable,
            "-m",
            "datamodel_code_generator",
            "--input",
            "openapi.yaml",
            "--input-file-type",
            "openapi",
            "--output-model-type",
            "pydantic_v2.BaseModel",
            "--capitalise-enum-members",
            "--field-constraints",
            # A property with a default can still not be null.
            "--strict-nullable",
            # A number is not true or false.
            "--strict-types",
            "bool",
            "--target-python-version",
            "3.14",
            "--disable-timestamp",
            "--formatters",
            "builtin",
            "--custom-file-header-path",
            "scripts/api-model-header.txt",
            "--output",
            str(models),
        ],
        cwd=ROOT,
        check=True,
    )
    subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--select",
            "I",
            "--fix",
            "--config",
            "backend/pyproject.toml",
            str(models),
        ],
        cwd=ROOT,
        check=True,
    )
    subprocess.run(
        [
            sys.executable,
            "-m",
            "ruff",
            "format",
            "--config",
            "backend/pyproject.toml",
            str(models),
        ],
        cwd=ROOT,
        check=True,
    )


def _generate(temporary: pathlib.Path) -> None:
    """Validate the specification and generate both definitions in isolation."""
    _validate_specification()
    _generate_client(temporary / CLIENT.name)
    _generate_models(temporary / MODELS.name)


def _contents(path: pathlib.Path) -> dict[str, bytes]:
    """Read a generated file, or every file of a generated folder.

    Returns:
        The bytes of each file by its place in the output, or nothing if the
        output is missing.
    """
    files = path.rglob("*") if path.is_dir() else [path]
    return {
        file.relative_to(path).as_posix(): file.read_bytes()
        for file in files
        if file.is_file()
    }


def _publish(temporary: pathlib.Path, *, check: bool) -> int:
    """Publish generated definitions or compare with their saved counterparts.

    Returns:
        Zero on success and one when a generated file is missing, stale or not
        generated any more.
    """
    status = 0
    for output in (MODELS, CLIENT):
        destination = ROOT / output
        generated = temporary / output.name
        if check:
            if _contents(destination) != _contents(generated):
                print(
                    f"{output} is missing or stale. "
                    "Regenerate the API definitions.",
                    file=sys.stderr,
                )
                status = 1
        elif generated.is_dir():
            shutil.rmtree(destination, ignore_errors=True)
            shutil.copytree(generated, destination)
        else:
            shutil.copyfile(generated, destination)
    return status


def main() -> int:
    """Run the generation or check command.

    Returns:
        Zero on success and one on validation, generation or drift failure.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check without updating generated files.",
    )
    args = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory() as temporary:
            directory = pathlib.Path(temporary)
            _generate(directory)
            return _publish(directory, check=args.check)
    except (
        OSError,
        subprocess.CalledProcessError,
        ValueError,
        yaml.YAMLError,
    ) as error:
        print(f"API generation failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
