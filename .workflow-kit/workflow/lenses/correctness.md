# Requirements and correctness

Does the change deliver the approved outcome, keep every invariant and stay in
scope?

- Trace each criterion from entry point to observable result, including
  boundaries, errors and assumptions about inputs.
- Try unusual, missing and ambiguous inputs, empty collections and state changes
  in unexpected order.
- Look for changes outside scope, and requirements met in letter while their
  purpose fails.

For each finding, give the criterion or invariant, the location and a scenario
with expected and actual behavior. Name any ambiguity that needs a human.
