# Compatibility and regression

Can existing consumers and workflows keep working under the agreed compatibility
and migration requirements?

- Find the consumers of changed APIs, schemas, configuration, files and
  commands. Compare old and new behavior, defaults, errors and output formats.
- Consider stored data, mixed versions, previously valid inputs, local
  customizations and documented integrations.
- Check dependency compatibility, migration order, deployment and rollback.
- Look for existing behavior that changes by accident, outside the approved
  change.

For each finding, give:

- the affected consumer or contract
- its old behavior, its new behavior and the impact
- whether the change was intended
- a check or comparison that shows the difference
- any migration, rollback or documentation gap
