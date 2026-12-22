# Reliability and resilience

Challenge whether the system can preserve consistent state and recover from
interruption, partial failures, repeated execution and concurrent operations.

## Investigate

- Trace side effects and state transitions across dependency and persistence
  boundaries. Consider interrupted execution, timeout with an uncertain
  outcome, partial writes and downstream failures.
- Check retries, duplicate execution, ordering, concurrency, stale state and
  recovery. Examine whether a repeated or overlapping operation could produce
  an inconsistent result or lose work.
- Assess cleanup, error propagation, rollback, recovery instructions and
  observability. Consider how operators determine the current state and resume
  safely.

## Evidence

Describe the starting state, relevant sequence of events, required invariant
and observed or plausible failure outcome. Point to the supporting code or
checks and explain what recovery or control is needed.
