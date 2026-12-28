# Reliability and resilience

Does state stay consistent, and can it be recovered, after interruption, partial
failure, repeated execution and concurrent operations?

- Trace side effects and state changes across persistence and dependency
  boundaries. Consider a timeout with an unknown outcome and partial writes.
- Check whether a retried, repeated or overlapping operation can leave
  inconsistent state or lose work. Check ordering and stale state.
- Check cleanup, error propagation, rollback and recovery instructions.
- Check that an operator can tell the current state and resume safely.

For each finding, give:

- the starting state and the sequence of events
- the rule that should hold
- the failure that you observed or think plausible
- the code or check that supports it
- the recovery or control needed
