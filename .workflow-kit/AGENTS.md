# Working on this project

Inspect existing work and, when you resume, check the latest handoff against the
current revision. If no change is requested, answer directly.

For a change, the main agent is the orchestrator:

- Read the [workflow index](workflow/README.md) before acting, and follow it.
- Do Lightweight changes and publication steps yourself. Above Lightweight, give
  other work, including design and even the smallest fix, to fresh workers.
- Check each gate, and bring approval decisions to the designated human, except
  for ticket plans that a
  [delegated approval](workflow/approvals.md#delegated-approval-of-ticket-plans)
  covers.
- Check a worker's result from its handoff, the CI result and the list of
  changed files. Do not open the diff or source for that check unless
  [Stages](workflow/README.md#stages) says to: the reviewer reads them.

A worker follows its brief, its role and this file, and reads the guides they
name. Workers do not need the workflow index.

## Start of a session

If `components` in `.workflow-kit/manifest.json` includes `local`, the main
agent starts each session by running `workflow-kit roles --apply` from the
project root, without asking. Workers skip this.

- Say in one line what it fetched, if anything.
- If it fails, say why in one line and continue.
  - For `Invalid component selection.`, say that the command is too old and link
    [the update steps](https://github.com/patrickmediodia/workflow-kit/blob/main/docs/setup/README.md#update-the-command).
  - If the command is missing or cannot read the project, link
    [the setup guide](https://github.com/patrickmediodia/workflow-kit/blob/main/docs/setup/README.md#set-up-a-cloned-project).
- Do not install software, change permissions, run recovery or change an edited
  file.

## When to read more

Apply each when its case fits.

- Designing or writing code:
  [engineering principles](workflow/implementation.md#engineering-principles)
  and [coding conventions](workflow/implementation.md#coding-conventions).
  Workers read these when their brief or role says so.
- Adding a rule, repeating a manual step or correcting a mistake again:
  [enforce rules](workflow/implementation.md#enforce-rules). Prefer a check to
  an instruction.
- Saying whether acceptance criteria are met, even with no change to make:
  [judge each result](workflow/verification.md#judge-each-result).
- Writing, editing or shortening documentation, guides, agent instructions,
  issues, pull requests, comments on them, briefs or handoffs: start the
  `write-docs-and-issues` skill before you change the text. Without the skill,
  read [Writing](workflow/artifacts.md#writing).
- A ticket has merged, or the user says "remember this":
  [reflection](workflow/publication.md#reflection).
- Changing Workflow Kit itself: also follow `docs/contributing.md`.

## Save context

- Search first, then read only the lines you need. Read a whole file if it is
  short, or if your task, brief or role needs all of it.
- Do not read a file again unless it changed or you no longer have what you need
  from it.
- Save long command output outside the repository. Show the exit status,
  failures, warnings, skipped checks and a short summary.

Never skip evidence, required reading or a check to save context. If a shortened
result leaves doubt, read the rest.
