"""Nothing here may ever end the processes of the computer that tests."""

import ast
import pathlib

CONVERTER = pathlib.Path(__file__).resolve().parents[1]
ROOT = CONVERTER.parent
SERVICE = "converter_service"
LOADERS = frozenset({"__import__", "import_module", "run_module", "run_path"})


def _loaded_by_name(node: ast.AST) -> list[str]:
    """Names what a call to a loader would import.

    Returns:
        The text arguments of the call, or nothing for other nodes.
    """
    if not isinstance(node, ast.Call):
        return []
    name = ast.unparse(node.func).rsplit(".", 1)[-1]
    if name not in LOADERS:
        return []
    return [
        argument.value
        for argument in node.args
        if isinstance(argument, ast.Constant)
        and isinstance(argument.value, str)
    ]


def _imported(node: ast.AST) -> list[str]:
    """Names what a node imports.

    Returns:
        The imported modules, or nothing for nodes that import nothing.
    """
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    if isinstance(node, ast.ImportFrom):
        module = node.module or ""
        return [module, *(f"{module}.{alias.name}" for alias in node.names)]
    return _loaded_by_name(node)


def _programs_outside_the_service() -> list[pathlib.Path]:
    folders = ("backend", "converter", "scripts")
    return [
        path
        for folder in folders
        for path in (ROOT / folder).rglob("*.py")
        if not path.is_relative_to(CONVERTER / SERVICE)
        and ".venv" not in path.parts
    ]


def test_no_test_imports_the_service() -> None:
    """The service starts by ending processes, so only containers load it."""
    programs = _programs_outside_the_service()
    assert pathlib.Path(__file__).resolve() in programs
    offenders = [
        str(path.relative_to(ROOT))
        for path in programs
        for node in ast.walk(ast.parse(path.read_bytes()))
        if any(SERVICE in name.split(".") for name in _imported(node))
    ]
    assert not offenders
