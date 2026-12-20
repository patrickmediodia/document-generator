"""Registers portable checks for the Google Python Style Guide."""

from pylint import lint

from pylint_plugins import module_imports


def register(linter: lint.PyLinter) -> None:
    """Registers the project's convention checkers with Pylint."""
    linter.register_checker(module_imports.ModuleImportsChecker(linter))
