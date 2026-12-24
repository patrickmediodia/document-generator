# Requirements and correctness

Challenge whether the change delivers the approved outcome, observes every
applicable invariant and stays within the approved scope.

## Investigate

- Trace the acceptance criteria through entry points, decisions, state changes
  and observable results. Check preconditions, postconditions, boundaries,
  error behavior and assumptions about inputs.
- Consider valid but unusual inputs, missing or ambiguous inputs, empty
  collections, state transitions in unexpected order and other domain-specific
  edge cases.
- Compare the implementation and actual behavior with requirements. Look for
  unintended changes outside scope and requirements that could be satisfied
  superficially while their intended outcome fails.

## Evidence

Identify the criterion or invariant, the affected location and a concrete
scenario with expected and actual behavior. Explain why the evidence
establishes a pass, failure or gap. Identify ambiguity that requires a
designated human decision.
