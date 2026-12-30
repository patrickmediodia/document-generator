"""Separate the generated models that Word and the HTTP API both use."""

import ast
import pathlib


def _classes(source: str) -> dict[str, ast.ClassDef]:
    """Read the generator's ordered classes after its header and imports.

    Returns:
        Classes in definition order.

    Raises:
        ValueError: The generator changed the layout of its output.
    """
    tree = ast.parse(source)
    if not ast.get_docstring(tree):
        raise ValueError("Unsupported generated model header")
    classes: dict[str, ast.ClassDef] = {}
    for node in tree.body[1:]:
        if not classes and isinstance(node, ast.ImportFrom):
            continue
        if (
            not isinstance(node, ast.ClassDef)
            or node.decorator_list
            or node.name in classes
        ):
            raise ValueError(
                f"Unsupported generated code at line {node.lineno}"
            )
        classes[node.name] = node
    return classes


def _shared_names(classes: dict[str, ast.ClassDef]) -> set[str]:
    """Follow model references from Word's four entry points.

    Returns:
        The classes needed in the child processes.

    Raises:
        ValueError: A required model is absent.
    """
    names = {"ErrorCode", "TemplateName", "Notice", "TemplateField"}
    if missing := names - classes.keys():
        raise ValueError(f"Missing generated models: {sorted(missing)}")
    pending = list(names)
    while pending:
        model = classes[pending.pop()]
        dependencies = {
            node.id
            for node in ast.walk(model)
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load)
        }
        new = (dependencies & classes.keys()) - names
        pending.extend(new)
        names.update(new)
    return names


def split(models: pathlib.Path, shared: pathlib.Path) -> None:
    """Write each generated class once and re-export shared types from the API.

    Args:
        models: The complete output to partition.
        shared: The file for the models Word needs.

    Raises:
        ValueError: A generated class has no source location.
    """
    source = models.read_text(encoding="utf-8")
    classes = _classes(source)
    names = _shared_names(classes)
    first = next(iter(classes.values()))
    header = "".join(source.splitlines(keepends=True)[: first.lineno - 1])
    api = [header]
    word = [header]
    api.extend(
        f"from app.{shared.stem} import {name}" for name in sorted(names)
    )
    api.append(f"__all__ = {sorted(classes)!r}")
    for name, node in classes.items():
        definition = ast.get_source_segment(source, node)
        if definition is None:
            raise ValueError(f"Missing generated source for {name}")
        target = word if name in names else api
        target.append(definition)
    models.write_text("\n\n".join(api) + "\n", encoding="utf-8")
    shared.write_text("\n\n".join(word) + "\n", encoding="utf-8")
