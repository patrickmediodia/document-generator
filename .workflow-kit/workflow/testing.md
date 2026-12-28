# Choosing tests

## Where to start

1. Start with a concrete failure that a user or another component would see.
2. Reuse a test that already catches the failure. Otherwise, write the simplest
   check that reliably exposes it, at the boundary where it happens.

For a reported slowdown or a speed target, a test is not enough. Measure before
and after under the same conditions.

## Interface changes

For a change that affects how people use an interface, check that:

- people can finish the task and recover from errors without help
- keyboard users can reach each control and see where focus is
- screen reader users can identify controls and hear errors
- nothing is clipped or broken, including on a narrow screen

Automated checks alone do not show that an interface is usable or accessible.
Say what still needs a person to try it.

## Show that a test can fail

When a test covers a behavior change or bug fix, or closes a gap, show that it
fails without the correct code and passes with it. Changes that keep behavior,
such as refactors, documentation and formatting, need no such proof.

Get the failure in one of these ways:

- **Before the change.** Run the new test.
- **After the change.** Undo the change in a throwaway copy, and keep the test.
  One run can cover several tests.
- **New code, or nothing to undo.** In a throwaway copy, plant a small bug in
  the behavior that the test covers.

Then check and record the result:

- **Right reason.** The test must fail because the behavior is wrong. Import,
  setup and collection errors and unrelated failures do not count.
- **Safe copy.** Never plant a bug in the working tree or a shared branch, or
  run one against shared services or data. Before you break anything, confirm
  that the test loads its code from the copy and passes there.
- **Record.** Put the revision, what you undid or planted, the test and how it
  failed in the handoff and the work record.
- **Not feasible.** Say why, and what you checked instead.
