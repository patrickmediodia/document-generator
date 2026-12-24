# Compatibility and regression

Challenge whether existing consumers and workflows can continue to operate
under the agreed compatibility and migration requirements.

## Investigate

- Identify callers and consumers of changed APIs, schemas, configuration,
  files, commands and other shared contracts. Compare old and new behavior,
  defaults, error semantics and output formats.
- Consider existing stored data, mixed versions, previously valid inputs,
  local customizations and documented integration paths.
- Check migration ordering, dependency compatibility, deployment and rollback.
  Look for existing behavior that changes accidentally outside the approved
  contract change.

## Evidence

Identify the affected consumer or contract, prior behavior, new behavior and
impact. Provide a representative compatibility check or comparison and
identify any migration, rollback or documentation gap. Distinguish intended
approved changes from unintended regressions.
