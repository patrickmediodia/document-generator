# Testing and verification

Challenge whether incorrect behavior could pass the existing checks and
whether the evidence establishes the agreed outcomes.

## Investigate

- Map tests and other evidence to acceptance criteria, invariants and relevant
  failure paths. Check that evidence covers the current revision.
- Imagine a plausible defect in a branch, state transition, validation,
  persistence operation or other behavior. Determine whether any current
  check would detect it. Test failures and boundaries as well as successes.
- Inspect assertions, fixtures, mocks, setup and expected results. Look for
  checks that pass without exercising the behavior, test implementation
  details in place of outcomes or hide integration assumptions.
- Use the [test-selection guidance](../testing.md) to identify checks that
  would expose important uncaught failures.

## Evidence

For each gap, describe the incorrect observable behavior that could pass,
the existing checks that miss it and the simplest suitable check to expose
it. Distinguish inspected, executed and unverified checks.
