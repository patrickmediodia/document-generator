# Implementation

## Worktrees and branches

The first implementer on a ticket sets up the worktree and reports its absolute
path and branch. Later workers get the path from the orchestrator and skip this
section.

Use one worktree per group of related changes. On a feature branch, each ticket
pull request needs its own worktree and branch.

1. Inspect existing worktrees and branches. If a worktree already belongs to
   this work or its group, reuse it and skip the other steps. On a feature
   branch, reuse only the worktree of this ticket pull request.
2. For a numbered issue, name the branch `<issue-id>-<issue-slug>`, with the
   unpadded number, a kebab-case slug and no provider prefix:
   `12-document-cli-help`.
3. Fetch the latest base branch from the authoritative remote. It is `main`
   unless your brief names another. In a repository that is genuinely
   local-only, use the local base.
4. Confirm that the branch name is unused, both locally and on the remote.
5. Create the branch in a separate worktree from that revision, for example
   with `git worktree add -b <branch> <path> origin/<base>`. In a local-only
   repository, use `<base>` alone.

Keep the work pending if the fetch fails or you cannot confirm the remote or
base. Never force a checkout, reset a branch, or move or discard unrelated
files and changes. Without Git, follow the project's process and work record.

## Implement and update the plan

- Make only the approved change, and preserve behavior outside its scope.
- As needed, check official documentation for the version of any library that
  you use or change. Reuse the research from planning.
- To add or adapt tests, see [choosing tests](testing.md#where-to-start), and
  [show that they can fail](testing.md#show-that-a-test-can-fail).
- For a change to how people use an interface, check
  [interface changes](testing.md#interface-changes).
- Check changed documentation for stale text and broken references.
- Self-review under [check the change](verification.md#check-the-change).
- Commit locally after each finished part and before every handoff. Do not push.
- If the approved plan or its [reuse decision](planning.md#research) no longer
  works, stop and report why. Do not redesign it.
- If your brief asks for pull request text, include it, say whether the real
  app was run, and mark where links and later results go.

## Engineering principles

Apply these to design, code and review, within the requirements and project
conventions:

- Single source of truth and separation of concerns.
- KISS, YAGNI and fail fast.
- Dependency injection: pass in clients, configuration and clocks, and assemble
  them at entry points.
- DRY, only for uses with the same meaning.
- The Boy Scout rule, only for small cleanups within the approved scope that
  keep behavior. Propose wider ones.

## Enforce rules

Agents miss instructions. In the project's code and agent instructions, when a
mistake happens twice or one failure would be costly, use the first of these
that works:

1. A design with one source of truth, or one supported way to do the task
2. A type, schema or generated file
3. A lint, script or test that runs locally and as a blocking CI job
4. An instruction, for what needs judgment

For an action that must never happen, use a setting or permission where it
happens, such as in the repository or cloud account. Changing one needs the
owner's approval. Use a host hook only if neither works, and name the hosts it
misses.

- Show that the check fails on the mistake. Its error says how to fix it.
- Treat a check that cannot run as failed.
- A check never replaces a required approval or independent review.
- Remove an instruction once a check fully covers it. Keep style guide links.
- Script a step that should give the same result every time, even if it has
  never gone wrong.
- Change the project's own files, never installed Workflow Kit files.
- Keep a table of rules and their checks in the contributor guide. Include an
  unenforced rule in that table only if breaking it would be costly.

## Coding conventions

Every programming or scripting language, including embedded scripts, needs these
documented and in place from its introduction:

- A named, linked style guide
- A linter and any available formatter, configured to match the guide and
  project conventions
- Lint limits on function complexity and the number of arguments, where the
  linter supports them
- How review covers what these tools miss
- Compatible tool versions or locked dependencies
- Reproducible local check commands, also run as blocking CI jobs

Each project chooses its own limits. Prefer stricter ones than the linter's
defaults, so that each function has a small responsibility, and check that the
rules are on, because many linters leave them off.

When you add a limit to existing code, suppress it for each function already
over it, or use the linter's baseline, so that new functions must still meet it.
Do not rewrite working code only to meet it.

When you change code:

- Keep stricter project requirements.
- Include human review of exceptions and rules that the tools cannot enforce.
- Explain targeted suppressions.
- Never write comments or docstrings about history or backwards compatibility.
  Describe what the code does now.
- Treat the need for a comment as a sign that the implementation should change.
  Rename, split, add a type or share a helper until the code explains itself.
- Keep a comment only for a reason that no code change can show, such as a bug in
  a library, a platform limit, or a security or data safety constraint. Give the
  reason, not what the code does. This applies even where a style guide asks for
  comments on tricky code.
- The two rules above do not cover other comments that a project, style guide or
  tool requires, such as docstrings, file descriptions, shell function headers
  and suppression reasons.

### Python

Follow the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html),
with strict typing. Keep lines within 80 columns, unless the project's own
standard sets another limit. Validate JSON shapes and values before use.

Even when lint passes, check these by hand:

- imports that use a permitted exception to the style guide, or are ambiguous or
  unresolved
- that each alias helps readers
- that each exemption for `typing`, `typing_extensions` and `collections.abc`
  serves type checking

### Bash

Follow the [Google Shell Style Guide](https://google.github.io/styleguide/shellguide.html).
Lint tracked scripts and Bash in CI workflows with
[ShellCheck](https://www.shellcheck.net/), and check formatting with
[shfmt](https://github.com/mvdan/sh): `shfmt -d -i 2 -ci -bn`. Review shell
semantics, quoting and failure handling.
