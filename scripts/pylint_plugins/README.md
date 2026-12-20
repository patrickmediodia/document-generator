# Pylint plugins

`C9001` (`direct-symbol-import`) checks each name in a `from` import.
When Astroid resolves a name to a function, class or other nonmodule value,
import the module and qualify the reference. For example, replace
`from math import sqrt as root` and `root(4)` with `import math` and
`math.sqrt(4)`. Importing a submodule such as `from os import path` is fine.

Review ambiguous names manually. The checker allows module aliases, future
statements and imports from `typing`, `collections.abc` and `typing_extensions`.
Check that aliases are justified and that the typing exemptions serve static
analysis or type checking under [Google's import rules](https://google.github.io/styleguide/pyguide.html#22-imports).

## Reuse in another project

Copy the `pylint_plugins/` package into a directory such as `tools/`.
Use the project's existing development environment. This repository uses
Python 3.14, Pylint 4.2 and Astroid 4.4. Run the following from the other
project's root, replacing `src` with the paths to check.

```sh
PYTHONPATH="$PWD/tools" uv run --locked pylint --load-plugins=pylint_plugins src
```

The parent directory on `PYTHONPATH` makes the package importable for this
command. Keep the package name unchanged so checker imports still work.

## Add a rule

1. Write a Pylint CLI test in `tests/` with a failing example and a valid
   counterpart. Check the diagnostic code and location.
2. Add a checker module alongside `module_imports.py`. Give the rule a unique
   message ID and symbolic name. Include a concrete fix in the diagnostic.
3. Import the module in `__init__.py` and register its checker in
   `register(linter)` alongside `ModuleImportsChecker`. Keep the checker
   independent of the application and analyze source without executing it.
4. Document the rule and its exceptions. In this repository, run
   `./scripts/test-unit.sh` and `./scripts/check-static.sh` from the root.
