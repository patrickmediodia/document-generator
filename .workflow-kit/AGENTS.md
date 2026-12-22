# Working on this project

Follow project instructions, conventions and host requirements. Inspect existing
work and, when resuming, check the latest handoff against the current revision.
Answer questions directly when no change is requested.

For changes, the main agent orchestrates and separate fresh workers execute
each assigned step. The orchestrator checks gates and presents decisions to
designated humans for approval. Every participant must read the
[workflow index](docs/workflow.md) and the sections it requires for their
assignment before acting. Use its routes for new changes and resumed pull
requests.

## Engineering principles

Follow the [engineering principles](docs/workflow/implementation.md#engineering-principles)
when designing, implementing or reviewing a change.

## Coding conventions

Follow the [coding conventions](docs/workflow/implementation.md#coding-conventions)
and applicable language guidance. Run required project checks before handoff.
When contributing to Workflow Kit itself, use the contributor-only development
checks in `docs/releasing.md`.

## Reflect at ticket completion

The host follows the [reflection procedure](docs/workflow/publication.md#reflection)
once per ticket after merge and any applicable deployment verification, or
immediately on an explicit "remember this" request.
