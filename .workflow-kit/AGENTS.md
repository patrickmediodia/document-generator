# Working on this project

Follow project instructions, conventions and host requirements. Inspect existing
work and, when resuming, check the latest handoff against the current revision.
Answer questions directly when no change is requested.

For changes, the main agent orchestrates and separate fresh workers execute
each assigned step. The orchestrator reads the
[workflow index](docs/workflow.md) before acting, uses its routes for new
changes and resumed pull requests, checks gates and presents decisions to
designated humans for approval.

If you were dispatched as a worker, follow your brief and role, plus these
project instructions. Read the workflow guides they name. You do not need the
workflow index.

## Engineering principles

Apply the
[engineering principles](docs/workflow/implementation.md#engineering-principles)
to design and code. Workers read them when their brief says so.

## Coding conventions

Apply the
[coding conventions](docs/workflow/implementation.md#coding-conventions) and
applicable language guidance to code. Workers read them when their brief says
so. Run required project checks before handoff. When contributing to Workflow
Kit itself, use the contributor-only development checks in
`docs/contributing.md`.

## Reflect at ticket completion

The host follows the [reflection procedure](docs/workflow/publication.md#reflection)
once per ticket after merge and any applicable deployment verification, or
immediately on an explicit "remember this" request.
