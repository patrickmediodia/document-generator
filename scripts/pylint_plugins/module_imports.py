"""Enforces module imports under Google Python Style Guide section 2.2."""

from astroid import exceptions
from astroid import nodes
from astroid import util
from pylint import checkers
from pylint import typing

_MESSAGES: dict[str, typing.MessageDefinitionTuple] = {
    "C9001": (
        "Import %s and use %s.%s instead of importing %s directly",
        "direct-symbol-import",
        "Import modules so readers can see where a symbol comes from.",
    ),
}


def _is_nonmodule(module: nodes.Module, name: str) -> bool:
    """Returns true only for a single, statically resolved nonmodule."""
    try:
        targets = module.igetattr(name)
        target = next(targets, None)
        if next(targets, None) is not None:
            return False
    except exceptions.InferenceError:
        return False
    return target is not None and not isinstance(
        target, (nodes.Module, util.UninferableBase)
    )


class ModuleImportsChecker(checkers.BaseChecker):
    """Reports direct imports of symbols that resolve to nonmodules."""

    name = "module-imports"
    msgs = _MESSAGES

    def visit_importfrom(self, node: nodes.ImportFrom) -> None:
        """Checks each name in a from-import separately."""
        if node.level or node.modname in (
            "__future__",
            "collections.abc",
            "typing",
            "typing_extensions",
        ):
            return
        try:
            module = node.do_import_module()
        except exceptions.AstroidBuildingError:
            return

        for name, _ in node.names:
            if _is_nonmodule(module, name):
                self.add_message(
                    "direct-symbol-import",
                    node=node,
                    args=(node.modname, node.modname, name, name),
                )
