# Choosing tests

## Where to start

Read only the sections relevant to the failure you want to catch. Keep the
project's required checks, [risk minimums](risk.md#risk-levels) and
[approval gates](approvals.md). No fixed test mix, coverage target or framework
is required.

### Test examples

To choose a test:

1. Start with a concrete failure that a user or another component would observe.
2. Check the architecture, test conventions, existing coverage and constraints
   such as available services and CI time.
3. Reuse an existing test if it already catches the problem. Otherwise, prefer
   the simplest check that reliably exposes it.

A rounding bug might need only a unit test. A rollback bug needs a test that
exercises the database boundary. If a new fixture, service or tool would help,
explain what it would catch and what it would cost to run and maintain.

## Show that a test can fail

When a test covers a behavior change or bug fix, or closes a gap, show that it
fails without the correct code and passes with it.

- **Before the change.** Run the new test first.
- **After the change.** In a throwaway copy, undo the change and keep the test.
  One run can cover several tests.
- **New code, or nothing to undo.** In a throwaway copy, plant a small bug in
  the behavior the test covers.

Then check and record the result.

- **Right reason.** The test must fail because the behavior is wrong. Import,
  setup and collection errors and unrelated failures do not count.
- **Safe copy.** Never plant a bug in the working tree or a shared branch, or
  run one against shared services or data. Confirm that the test loads its code
  from the copy and passes there before you break anything.
- **Record.** In the handoff and work record, give the revision, what you undid
  or planted, the test and how it failed.
- **Not feasible.** Say why, such as a service you cannot reach, and what you
  checked instead.

Changes that keep behavior the same, such as refactors, documentation and
formatting, need no such proof. Writing tests first, mutation tools and mutation
scores are optional.

## User interfaces

When a change affects how people interact with a product, consider:

- **Usability.** Can representative users complete the task and recover from
  errors without help?
- **Accessibility.** Can keyboard users reach each control and see where focus
  lands? Can screen reader users identify controls and hear errors?
- **Visual regression.** Do screenshots taken under consistent conditions,
  including a narrow screen, show clipped or broken layout?

Automated checks alone cannot establish usability or accessibility. Flag
questions that need human evaluation and distinguish them from observed results.

## Performance

For a reported slowdown, an agreed target or a likely change in latency,
throughput, memory use or responsiveness, measure the affected operation under a
representative workload. Compare it with the previous revision, using the same
data, concurrency and environment, and with any agreed budget.

Report the conditions, results and uncertainty. Flag missing measurements and
limit conclusions to the workload you tested.
