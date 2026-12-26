"""Regenerate committed API definitions or check for drift."""

import argparse
import pathlib
import shutil
import subprocess
import sys
import tempfile

import yaml
from yaml import nodes

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODELS = pathlib.Path("backend/api/app/api_models.py")
TYPES = pathlib.Path("frontend/src/api-types.ts")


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


def _generate_types(types: pathlib.Path) -> None:
    """Generate the frontend's types, which also validates the specification."""
    frontend = ROOT / "frontend"
    frontend_tools = frontend / "node_modules/.bin"
    # The TypeScript generator validates using the configured Redocly rules.
    subprocess.run(
        [
            str(frontend_tools / "openapi-typescript"),
            "openapi.yaml",
            "--redocly",
            str(frontend / "redocly.yaml"),
            "--output",
            str(types),
        ],
        cwd=ROOT,
        check=True,
    )
    subprocess.run(
        [
            str(frontend_tools / "prettier"),
            "--config",
            str(frontend / ".prettierrc.json"),
            "--write",
            str(types),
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
    _generate_types(temporary / TYPES.name)
    _generate_models(temporary / MODELS.name)


def _publish(temporary: pathlib.Path, *, check: bool) -> int:
    """Publish generated definitions or compare with their saved counterparts.

    Returns:
        Zero on success and one when a generated file is missing or stale.
    """
    status = 0
    for output in (MODELS, TYPES):
        destination = ROOT / output
        generated = temporary / output.name
        if not check:
            shutil.copyfile(generated, destination)
        elif (
            not destination.is_file()
            or destination.read_bytes() != generated.read_bytes()
        ):
            print(
                f"{output} is missing or stale. "
                "Regenerate the API definitions.",
                file=sys.stderr,
            )
            status = 1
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
