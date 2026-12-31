# Workflow Kit

This project uses [Workflow Kit v0.6.0](https://github.com/patrickmediodia/workflow-kit/releases/tag/v0.6.0)
at commit `e02dafc0a2e550cc94f6048828851504f2c28988`, with `--local`.
Follow [AGENTS.md](../../AGENTS.md). Orchestrators also follow the
[workflow index](../../.workflow-kit/workflow/README.md), and workers follow their brief and role.

- [Set up a clone or worktree](#set-up-a-clone-or-worktree)
- [Manage Workflow Kit](#manage-workflow-kit)

## How changes are made

For a Lightweight change, the orchestrator follows the
[short path](../../.workflow-kit/workflow/README.md#short-path-for-lightweight-changes),
with approval but no new issue, workers or independent review. A ticket plan that
the orchestrator approves under a
[delegated approval](../../.workflow-kit/workflow/approvals.md#delegated-approval-of-ticket-plans)
does not take that path. For other changes,
[plan the change](../../.workflow-kit/workflow/planning.md) and obtain the
[initial approval](../../.workflow-kit/workflow/approvals.md#initial-approval) before
publishing the issue and starting implementation. Follow the
[worktree and branch convention](../../.workflow-kit/workflow/implementation.md#worktrees-and-branches),
the [review procedure](../../.workflow-kit/workflow/review.md) and the
[final approval gate](../../.workflow-kit/workflow/approvals.md#final-approval).

The PR template defaults to `Closes #...`. Repeat the keyword for each completed
issue when merging into the default branch, for example `Closes #12, Closes #34`.
Use `Refs #56` for partial or related work, and use only `Refs` when no issue
should close. Follow the [merge safeguards and closure checks](../../.workflow-kit/workflow/publication.md)
before and after merge.

Every run that dispatches a worker requires verified state publication through a
running writer, including planning, manual workers and resumed work. The writer
needs Linux and runs from a Workflow Kit v0.6.0 checkout or verified archive
outside this project. Installing the `workflow-kit` command alone does not set it
up. Start the writer and confirm it is ready before dispatching or resuming work.
Keep affected work pending if the writer or saved state is unavailable or
unconfirmed. Follow the
[v0.6.0 state publication guide](https://github.com/patrickmediodia/workflow-kit/blob/e02dafc0a2e550cc94f6048828851504f2c28988/docs/monitor/README.md).
The terminal viewer is optional.

## Set up a clone or worktree

Git ignores `.claude/`, `.codex/` and `.agents/`, so each clone and worktree
needs its own worker roles and skills. You need Git, uv, Python 3.14 and access
to the Workflow Kit repository on GitHub.

1. Install the `workflow-kit` command, once for each computer. This also updates
   a command older than v0.5.0, which cannot read this project.

   ```sh
   uv tool install --reinstall --python 3.14 \
     "git+https://github.com/patrickmediodia/workflow-kit@e02dafc0a2e550cc94f6048828851504f2c28988"
   ```

2. From the project root, preview the roles and kit skills, then create them.

   ```sh
   workflow-kit roles
   workflow-kit roles --apply
   ```

3. Install the project's [`pr-media` skill](../../skills/pr-media/SKILL.md) for both
   agents.

   ```sh
   mkdir -p .claude/skills .agents/skills
   cp -R skills/pr-media .claude/skills/
   cp -R skills/pr-media .agents/skills/
   ```

4. Check the result, then restart your agent.

   ```sh
   workflow-kit status
   git status
   ```

Run step 3 again after `skills/pr-media/` changes, for example after a pull. It
overwrites the copies, so edit only the file in `skills/`. `workflow-kit status`
does not check them.

The kit tells the main agent to run `workflow-kit roles --apply` at the
[start of a session](../../.workflow-kit/AGENTS.md#start-of-a-session), but an agent
can skip it, for example when you only ask a question. Do step 2 yourself in a
new clone or worktree. The command does not copy `pr-media`.

- Claude Code asks before it runs the command, unless you chose not to be asked
  again.
- Codex's default sandbox blocks the download without asking. Run the command in
  your own terminal, then restart Codex. Codex loads the project's worker roles
  only in a project you trust.

`workflow-kit status` lists missing and outdated roles and kit skills, for
example after a pull or a branch switch. See
[local roles](https://github.com/patrickmediodia/workflow-kit/blob/e02dafc0a2e550cc94f6048828851504f2c28988/docs/setup/manager.md#local-roles)
for worktrees, CI and cloud sessions, and
[what you trust](https://github.com/patrickmediodia/workflow-kit/blob/e02dafc0a2e550cc94f6048828851504f2c28988/docs/setup/manager.md#what-you-trust)
when a session fetches files.

## Manage Workflow Kit

The `workflow-kit` command manages `.workflow-kit/`, the issue and pull request
templates in `.github/`, the marked link in `AGENTS.md` and the marked lines in
`.gitignore`. Under `--local` it also creates, without tracking them, the worker
roles in `.codex/agents/` and `.claude/agents/` and its skills in
`.agents/skills/` and `.claude/skills/`. Keep project rules outside these files
so that upgrades and removal stay clean.

| Command | Action |
| --- | --- |
| `workflow-kit status` | Show the installed version, hosts, local edits and outdated roles and skills |
| `workflow-kit status --check` | Check for a newer release |
| `workflow-kit roles` | Preview creating or refreshing the worker roles and kit skills |
| `workflow-kit upgrade` | Preview the newest release |
| `workflow-kit use --host codex claude` | Preview a change of hosts, naming every host to keep |
| `workflow-kit uninstall` | Preview removal of unchanged managed files |

Review a preview, then repeat the command with `--apply` as described in the
[setup guide](https://github.com/patrickmediodia/workflow-kit/blob/e02dafc0a2e550cc94f6048828851504f2c28988/docs/setup/README.md#switch-releases-or-roll-back).
Do not edit the installed roles or skills. Nothing in `.claude/`, `.codex/` or
`.agents/` belongs in Git.

Codex and Claude Code have the same eight roles. The Claude Code roles need
version 2.1.354 or later. See the
[role guide](https://github.com/patrickmediodia/workflow-kit/blob/e02dafc0a2e550cc94f6048828851504f2c28988/adapters/README.md)
to check or customize them.

With `--local` there is no `.claude/rules/workflow-kit.md`, so Claude Code learns
the workflow from `AGENTS.md`. It reads that file directly only when there is no
`CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` in the working directory or
above. Your personal `~/.claude/CLAUDE.md` does not count. If you have one of the
first three, import the project rules with `@AGENTS.md` in the `CLAUDE.md` beside
`AGENTS.md`, creating it if needed.

### Skills

The kit installs `drive-to-completion`, `pause-work`, `prepare-release`,
`resume-work`, `review-artifact`, `review-overview` and `write-docs-and-issues`.
Agents start `write-docs-and-issues` themselves. The others run only when you
invoke them, for example with `$review-overview` in Codex or `/review-overview`
in Claude Code.

To assess a release, run `$prepare-release` in Codex or `/prepare-release` in
Claude Code. Give the upstream repository, release channel and release guide.
The skill recommends whether to release one commit. It grants no approval and
publishes nothing.

See [optional integrations](https://github.com/patrickmediodia/workflow-kit/blob/e02dafc0a2e550cc94f6048828851504f2c28988/docs/setup/integrations.md)
for what each does. A personal Claude Code skill with the same name takes
priority, so remove old copies from `~/.claude/skills/`.

The `pr-media` skill belongs to this project. Its only tracked copy is
[`skills/pr-media/SKILL.md`](../../skills/pr-media/SKILL.md), and
[setup](#set-up-a-clone-or-worktree) copies it for each agent. Agents may invoke
it themselves. Leave it in place when changing releases. Attaching media needs
[GitHub CLI](https://cli.github.com/) 2.99.0 or later.

### After a release change

The manager does not manage this guide, the README or the project rules in
`AGENTS.md`, and `workflow-kit status` does not report when they are out of date.
After any release change, update them by hand.

- In this guide, update the version, commit, pinned links and install commands.
- [Development](getting-started.md#check-the-code) names the release whose
  contributor checks the project adopted. Change it only when the project adopts
  a later release's checks.
- In `AGENTS.md`, check the opening paragraph on what the orchestrator and
  workers read against the selected release.

After uninstalling, repair or remove the remaining links to `.workflow-kit/` in
`AGENTS.md`, this guide, the README and `pr-media`. Other clones keep their
ignored roles and skills, so follow the
[cleanup steps](https://github.com/patrickmediodia/workflow-kit/blob/e02dafc0a2e550cc94f6048828851504f2c28988/docs/setup/manager.md#clean-up-other-clones).
The [MIT license](../../.workflow-kit/LICENSE) also covers the check scripts adapted
from Workflow Kit. Keep a copy of that notice if those files stay after an
uninstall.
