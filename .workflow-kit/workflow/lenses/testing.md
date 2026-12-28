# Testing and verification

Could wrong behavior pass the existing checks, and does the evidence prove the
agreed outcomes?

- Map the evidence to criteria, invariants and failure paths.
- Check that the evidence is for the current revision.
- Imagine a plausible defect, and ask which check would catch it. Cover failures
  and boundaries as well as successes.
- Inspect assertions, fixtures, mocks and setup. Look for checks that pass
  without exercising the behavior.
- Look for checks that test implementation details instead of outcomes, or that
  hide integration assumptions.
- Use [choosing tests](../testing.md) to pick checks for important gaps.

For each gap, give:

- the wrong behavior that could pass
- the existing checks that miss it
- the simplest check that would catch it
