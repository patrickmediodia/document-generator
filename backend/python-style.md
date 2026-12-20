# Python style audit

This audit covers [the package](app/__init__.py), [the API](app/main.py) and
[the health test](tests/test_health.py) for [issue #13](https://github.com/patrickmediodia/document-generator/issues/13).
Section numbers refer to the [Google Python Style Guide at c0dac57](https://github.com/google/styleguide/blob/c0dac57f2c52b7ddd228d5ffdf4040436f4d8880/pyguide.md).
That revision skips 2.15 and 3.9. Each language row covers the section's
decision, including exceptions. Definitions and trade-offs provide context.

Run `./scripts/check-static.sh` from the repository root. See the
[backend commands](../README.md#check-one-stack) to run individual checks.
In review, inspect changed code against the relevant rows, including any
previously absent constructs. Record exceptions and their reasons with the
review evidence. Tool names indicate partial automated coverage. **Review**
means a reader must check the rule. **N/A** explains why a rule did not apply
to these files.

The [Pylint configuration](pylintrc) comes from
[the same revision](https://github.com/google/styleguide/blob/c0dac57f2c52b7ddd228d5ffdf4040436f4d8880/pylintrc)
under [Apache 2.0](LICENSE.pylintrc). Setting `jobs=1` instead of `4` avoids
multiprocessing sockets in restricted environments without changing lint rules.

## Language rules

| Section | Check | Evidence and review guidance |
| --- | --- | --- |
| 2.1 Lint | Pylint + review | Check both directories with the [project configuration](pylintrc). No inline suppressions or unused arguments. Require narrow, explained exceptions. |
| 2.2 Imports, including 2.2.4.1 | Pylint C9001 + review | `fastapi`, `testclient` and `main` are modules or packages. No aliases. Direct typing imports follow 3.19.12. See the import example below. |
| 2.3 Packages | Ruff TID252 + review | `from app import main` starts at the package root. No relative or abbreviated paths. |
| 2.4 Exceptions | Ruff BLE001 + review | No exception handlers or custom exceptions. Only pytest uses assertions, for expected HTTP status and payload. Never rely on assertions for application validation. |
| 2.5 Mutable globals | Review | Uvicorn loads the public ASGI entry point `app.main:app`. Registration happens once on import. The handler returns a fresh dictionary and stores no request state on the application. |
| 2.6 Nested definitions | N/A | All definitions are at module scope. |
| 2.7 Comprehensions and generator expressions | N/A | The response is a literal. No comprehensions or generator expressions. |
| 2.8 Iteration and operators | Review | Dictionary equality checks the whole payload. No custom comparisons or iteration. |
| 2.9 Generators | N/A | No yields or generator resources. |
| 2.10 Lambdas | N/A | Only named functions. |
| 2.11 Conditional expressions | N/A | No conditional expressions. |
| 2.12 Defaults | Ruff B006 | Neither function has arguments or defaults. |
| 2.13 Properties | N/A | No properties. |
| 2.14 Truth tests | Review | The test compares exact values. A nonempty error payload would also be truthy. |
| 2.16 Scope | N/A | No closures or captured loop variables. |
| 2.17 Decorators | Review | FastAPI's `@app.get` registers the tested route without external I/O. No custom decorators, static methods or class methods. |
| 2.18 Threading | N/A | No application-managed threads or shared writes in the handler. |
| 2.19 Advanced features | Review | `TypedDict` comes from the standard library. No custom metaclasses, reflection or dynamic patching. |
| 2.20 Future imports | N/A | Python 3.14.x supports the syntax used directly. |
| 2.21 Annotated code | mypy + Ruff ANN | The public handler and test both declare return types. Check that the types describe the actual contract. |

## Style rules

| Section | Check | Evidence and review guidance |
| --- | --- | --- |
| 3.1 Semicolons | Ruff format | No semicolons between or after statements. |
| 3.2 Line length | Ruff E501 + review | Lines fit 80 columns without continuation backslashes. Check the guide's exceptions for imports, long URLs, paths, flags, constants and lint directives before splitting. |
| 3.3 Parentheses | Review | No redundant grouping around the return or assertions. |
| 3.4 Indentation, 3.4.1 commas | Ruff format | Four spaces per block. Single-line literals need no trailing comma. Recheck multiline containers and singleton tuples separately. |
| 3.5 Blank lines | Ruff format | Two blank lines separate module-level definitions. |
| 3.6 Whitespace | Ruff format | Compare spacing in `payload: object = ...`, `response_model=...` and equality tests. |
| 3.7 Shebang | N/A | Uvicorn and pytest import these files. None is a direct executable. |
| 3.8, 3.8.1 Docstrings | Ruff D + review | Triple double quotes and concise summaries. Verify that the text explains purpose accurately. |
| 3.8.2 Modules | Review | Package and API docstrings identify their roles. No backend license has been specified for file headers. The Workflow Kit and Pylint licenses cover their own materials. |
| 3.8.2.1 Tests | Review | The optional test module summary identifies the public endpoint. The test docstring explains what the frontend consumes. |
| 3.8.3 Functions | Review | The handler's summary and signature describe its return. Neither function takes arguments, yields or documents a public exception contract. The test returns `None`. |
| 3.8.3.1 Overrides | N/A | No overridden methods. |
| 3.8.4 Classes | Review | The `HealthResponse` docstring describes the payload and documents the required `status` key under `Attributes`. |
| 3.8.5 Comments | Review | The route comment explains why its published schema differs from the more precise return type. |
| 3.8.6 Language | Review | Summaries and comments use sentence capitalization and punctuation. Check spelling and clarity when editing. |
| 3.10 Strings | Ruff format + review | Consistent double quotes. Only literals, no interpolation or concatenation. |
| 3.10.1 Logging, 3.10.2 Errors | N/A | No logging calls or constructed error messages. |
| 3.11 Resources | Review | The test uses `with` to close `TestClient` on success or failure. |
| 3.12 TODOs | N/A | No TODO comments. |
| 3.13 Imports | Ruff I + review | Imports follow module docstrings. Standard library precedes FastAPI, which precedes project modules. Typing symbols can share a line. |
| 3.14 Statements | Ruff format | One statement per line with separate indented bodies. |
| 3.15 Accessors | N/A | No getters or setters. |
| 3.16, 3.16.1 Names | Review | `response` and `payload` distinguish HTTP from decoded data. No cryptic abbreviations or redundant type suffixes. |
| 3.16.2 Conventions, 3.16.2.1 exemptions | Ruff N + review | `HealthResponse` uses CapWords and `test_health_returns_ok` describes expected behavior. No foreign naming scheme required. |
| 3.16.3 Files | Review | Importable lowercase Python filenames use underscores and no dashes. |
| 3.16.4 Visibility | Review | `app` and `health` are public. No private helpers, custom dunder names or module constants. |
| 3.16.5 Mathematical notation | N/A | No mathematical variables. |
| 3.17 Main | Review | Importing the API registers the route without starting a server. No executable entry point inside these modules. |
| 3.18 Length | Review | Each function has one purpose. Both fit comfortably below the guide's suggestion to reconsider functions over 40 lines. |

## 3.19 Type annotations

| Section | Check | Evidence and review guidance |
| --- | --- | --- |
| 3.19.1 General | mypy + review | The handler promises `HealthResponse` and the test returns `None`. See stricter local requirements below. |
| 3.19.2 Line breaks | Ruff format | Both signatures fit one line. |
| 3.19.3 Forward references | N/A | The response type is defined before use. |
| 3.19.4 Defaults | N/A | Neither signature has default values. |
| 3.19.5 None | mypy | The test uses `-> None`. No nullable arguments. |
| 3.19.6 Aliases | N/A | The response is a distinct dictionary type. No type aliases. |
| 3.19.7 Suppressions | mypy + review | No type ignores. Check the reason and error code for any future exception. |
| 3.19.8 Variables | Review | `payload: object` explicitly limits use of decoded JSON. No legacy type comments. |
| 3.19.9 Tuples and lists | N/A | Neither collection appears. |
| 3.19.10 Type variables | N/A | No user-defined type variables. |
| 3.19.11 Strings | Review | The response uses text keys and a string literal. No binary data or legacy text types. |
| 3.19.12 Typing imports | Review | Import `Literal` and `TypedDict` directly from `typing`. The concrete response model preserves the existing OpenAPI schema. |
| 3.19.13 Conditional imports | N/A | No type-only import blocks. FastAPI reads annotations at runtime. |
| 3.19.14 Cycles | Review | The test imports the API. The API imports only the standard library and FastAPI. |
| 3.19.15 Generics | mypy | The route model specifies both dictionary key and value types. |

### Where reviewers make the decision

For §2.2, the [Pylint plugin](../scripts/pylint_plugins/README.md) reports
`C9001` for `from math import sqrt` even when the function is used. Write
`import math` and call `math.sqrt(4)`. Check ambiguous or unresolved names
manually. Confirm aliases meet §2.2.4 and direct imports from `typing`,
`collections.abc` and `typing_extensions` support static analysis or type
checking under §2.2.4.1.

The project goes beyond §§3.19.1 and 3.19.7. Strict mypy checks all functions,
including tests. Explicit `Any` and bare `# type: ignore` are errors.
An inferred `Any` can still come from framework code. Check that the test
treats decoded JSON as `object` and verifies the complete expected value.
In application code, validate before use with ordinary control flow.
