"""Nothing here may ever end the processes of the computer that tests."""

import ast
import pathlib
import re

import containers

CONVERTER = pathlib.Path(__file__).resolve().parents[1]
ROOT = CONVERTER.parent
SERVICE = "converter_service"
ENDING = CONVERTER / SERVICE / "ending.py"
# A call that signals every process, however it is written.
ENDS_ALL = re.compile(r"kill\w*\(\s*-\s*1\b")
REFUSAL = "The converter runs only as process 1 of its container."
# Runs the service beside a harmless process, as a child of this one.
BESIDE_A_BYSTANDER = """
import subprocess
bystander = subprocess.Popen(["sleep", "60"])
service = subprocess.run(
    ["python3", "-m", "converter_service"], capture_output=True, timeout=20
)
print(service.returncode, bystander.poll(), service.stderr.decode())
"""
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


def test_only_one_file_can_end_all_processes() -> None:
    """The call stands in one function, directly behind its check."""
    files = [
        path
        for folder in ("backend", "converter", "scripts", ".github")
        for path in (ROOT / folder).rglob("*")
        if path.suffix in {".py", ".sh", ".yml"} and ".venv" not in path.parts
    ]
    assert [p for p in files if ENDS_ALL.search(p.read_text())] == [ENDING]

    functions = [
        node
        for node in ast.walk(ast.parse(ENDING.read_bytes()))
        if isinstance(node, ast.FunctionDef)
    ]
    assert [function.name for function in functions] == ["end_all_others"]
    check = functions[0].body[1]
    assert isinstance(check, ast.If)
    assert ast.unparse(check.test) == "os.getpid() != 1"
    assert ast.unparse(check.body[-1]).startswith("sys.exit(")


def test_refuses_when_not_process_one() -> None:
    """Inside a container, so that a mistake ends only the test's processes."""
    done = containers.run_once(
        containers.TEST_IMAGE, ["python3", "-c", BESIDE_A_BYSTANDER]
    )
    assert done.stdout.decode() == f"1 None {REFUSAL}\n\n", done
