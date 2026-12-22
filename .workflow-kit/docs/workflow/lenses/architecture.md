# Architecture and maintainability

Challenge design choices that make the change unnecessarily complex, tightly
coupled, inconsistent with project conventions or difficult to evolve safely.

## Investigate

- Trace boundaries between domain rules, persistence, infrastructure and
  presentation. Check ownership of shared rules and state, dependencies,
  interfaces and failure responsibilities.
- Apply the project's
  [engineering principles](../implementation.md#engineering-principles).
  Examine repeated knowledge, indirect control flow, unused abstractions,
  duplicated behavior, implicit dependencies and unclear responsibilities.
- Compare plausible simpler designs against the approved requirements,
  existing callers and error handling. Look for future changes that would
  require coordinated edits in unrelated components.

## Evidence

Identify the affected design boundary, actual dependency or duplicated rule
and the consequence for the present change. When proposing a simpler design,
explain how it would preserve required behavior and assess its trade-offs.
