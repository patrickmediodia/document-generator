# Workflow Kit

This project uses [Workflow Kit v0.4.0](https://github.com/patrickmediodia/workflow-kit/releases/tag/v0.4.0)
at commit `b147e2b490ab84888e368e445827f9d5422060e9`.
Follow [AGENTS.md](../AGENTS.md). Orchestrators also follow the
[workflow index](../.workflow-kit/workflow/README.md), and workers follow their brief and role.
See [Manage Workflow Kit](#manage-workflow-kit) to set up a clone or change the installation.

For a Lightweight change, the orchestrator follows the
[short path](../.workflow-kit/workflow/README.md#short-path-for-lightweight-changes),
with approval but no new issue, workers or independent review. For other changes,
[plan the change](../.workflow-kit/workflow/planning.md) and obtain the
[initial approval](../.workflow-kit/workflow/approvals.md#initial-approval) before
publishing the issue and starting implementation. Follow the
[worktree and branch convention](../.workflow-kit/workflow/implementation.md#worktrees-and-branches),
the [review procedure](../.workflow-kit/workflow/review.md) and the
[final approval gate](../.workflow-kit/workflow/approvals.md#final-approval).

The PR template defaults to `Closes #...`. Repeat the keyword for each completed
issue when merging into the default branch, for example `Closes #12, Closes #34`.
Use `Refs #56` for partial or related work, and use only `Refs` when no issue
should close. Follow the [merge safeguards and closure checks](../.workflow-kit/workflow/publication.md)
before and after merge.

Every run that dispatches a worker requires verified state publication through a
running writer, including planning, manual workers and resumed work. The writer
needs Linux and runs from a Workflow Kit v0.4.0 checkout or verified archive
outside this project. Installing the `workflow-kit` command alone does not set it
up. Start the writer and confirm it is ready before dispatching or resuming work.
Keep affected work pending if the writer or saved state is unavailable or
unconfirmed. Follow the
[v0.4.0 state publication guide](https://github.com/patrickmediodia/workflow-kit/blob/b147e2b490ab84888e368e445827f9d5422060e9/docs/monitor.md).
The terminal viewer is optional.

## Manage Workflow Kit

The `workflow-kit` command manages `.workflow-kit/`, the issue and pull request
templates in `.github/`, the worker roles in `.codex/agents/` and
`.claude/agents/`, `.claude/rules/workflow-kit.md` and the marked link in
`AGENTS.md`. Keep project rules outside these files so that upgrades and removal
stay clean.

Install or update the pinned command with uv before running it in this project.
The v0.3.0 and earlier commands cannot manage this installation.

```sh
uv tool install --reinstall --python 3.14 \
  "git+https://github.com/patrickmediodia/workflow-kit@b147e2b490ab84888e368e445827f9d5422060e9"
```

Git ignores the worker roles, so create them in each new clone and worktree.
Preview first, then apply from the project root.

```sh
workflow-kit roles
workflow-kit roles --apply
```

`workflow-kit status` tells you when to run this again, for example after a pull
or a branch switch. Do not edit the role files. See
[local roles](https://github.com/patrickmediodia/workflow-kit/blob/b147e2b490ab84888e368e445827f9d5422060e9/docs/setup/manager.md#local-roles) for worktrees, CI and
cloud sessions.

| Command | Action |
| --- | --- |
| `workflow-kit status` | Show the installed version, hosts and any local edits |
| `workflow-kit status --check` | Check for a newer release |
| `workflow-kit roles` | Preview creating or refreshing the worker roles |
| `workflow-kit upgrade` | Preview the newest release |
| `workflow-kit use --host codex claude` | Preview a change of hosts, naming every host to keep |
| `workflow-kit uninstall` | Preview removal of unchanged managed files |

Review a preview, then repeat the command with `--apply` as described in the
[setup guide](https://github.com/patrickmediodia/workflow-kit/blob/b147e2b490ab84888e368e445827f9d5422060e9/docs/setup.md#switch-releases-or-roll-back).

This command cannot return to v0.3.0 or earlier, and `workflow-kit rollback` has
no earlier selection to restore. To return to v0.3.0, revert the upgrade pull
request and reinstall the old command.

```sh
uv tool install --reinstall --python 3.14 \
  "git+https://github.com/patrickmediodia/workflow-kit@7faaf20ff628451fcc190750c46d4b558204e407"
```

In each clone or worktree where you created local roles, also delete the ignored
`.gitignore` in `.codex/agents/` and `.claude/agents/` that starts with
`# Created by workflow-kit`.

Codex and Claude Code have the same eight roles. The Claude Code roles need
version 2.1.354 or later. See the
[role guide](https://github.com/patrickmediodia/workflow-kit/blob/b147e2b490ab84888e368e445827f9d5422060e9/adapters/README.md)
to check or customize them. Claude Code loads the workflow through
`.claude/rules/workflow-kit.md`. By default, it reads the project rules in
`AGENTS.md` directly only when there is no `CLAUDE.md`, `.claude/CLAUDE.md` or
`CLAUDE.local.md` in the working directory or above. Your personal
`~/.claude/CLAUDE.md` does not count. If you add any of the first three, import
the project rules with `@AGENTS.md` in the `CLAUDE.md` beside `AGENTS.md`,
creating it if needed.

The `verify-acceptance`, `review-overview` and `review-artifact` skills are
unmanaged copies from v0.4.0, kept identical in `.agents/skills/` for Codex and
`.claude/skills/` for Claude Code. They run only when you invoke them, for
example with `$verify-acceptance` in Codex or `/verify-acceptance` in Claude
Code. Their only local change is the `.workflow-kit/` path prefix. When
changing releases, copy the matching skills to both folders by hand and reapply
that prefix.

The `pr-media` skill belongs to this project and is not copied from Workflow Kit.
Agents may invoke it themselves to show a change working in its pull request.
Keep it identical in both folders, and leave it in place when changing releases.
Attaching media needs [GitHub CLI](https://cli.github.com/) 2.99.0 or later.

The manager does not manage this guide, the README or the project rules in
`AGENTS.md`, and `workflow-kit status` does not report when they are out of date. After any
release change, update them by hand.

- In this guide and [Development](development.md), update the version, commit,
  pinned links and install command.
- In `AGENTS.md`, check the opening paragraph on what the orchestrator and
  workers read against the selected release.

After uninstalling, repair or remove the remaining links to `.workflow-kit/` in
`AGENTS.md`, this guide, the README and the skills. Other clones keep their ignored role
files, so follow the
[cleanup steps](https://github.com/patrickmediodia/workflow-kit/blob/b147e2b490ab84888e368e445827f9d5422060e9/docs/setup/manager.md#local-roles). The
[MIT license](../.workflow-kit/LICENSE) also covers the copied skills and the check
scripts adapted from Workflow Kit. Keep a copy of that notice if those files stay
after an uninstall.
