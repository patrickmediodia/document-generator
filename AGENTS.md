# Repository guidelines

## Coding conventions

### Frontend

- Follow Google's TypeScript conventions when editing `.ts` or `.tsx` files. Use
  two-space indentation, single quotes, semicolons, and named exports for
  application code. [Google TypeScript Style Guide](https://google.github.io/styleguide/tsguide.html)
- Keep TypeScript strict. Treat unvalidated API data as `unknown` and narrow it
  before use. Use `import type` for imports used only as types.
- Use shadcn/ui for shared UI components. Keep them in
  `frontend/src/components/ui/` and use the theme tokens in
  `frontend/src/styles.css`. When adding or changing a shadcn component, consult
  the [upstream shadcn agent skill](https://raw.githubusercontent.com/shadcn-ui/ui/main/skills/shadcn/SKILL.md).

### Backend

- Follow Google's Python conventions when editing `.py` files. Use four-space
  indentation, type annotations and Google-style docstrings. Review changes
  against the [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html).
  The [Pylint plugin](scripts/pylint_plugins/README.md)
  flags direct imports of resolved nonmodule symbols. Review unresolved
  imports, alias choices and typing exemptions even when lint passes.
- Treat unvalidated JSON as `object` and check its shape and values before use.
  Even with [strict mypy](backend/pyproject.toml) (`disallow_any_explicit`,
  `ignore-without-code`), `response.json()` can still yield an inferred `Any`.

## Agent workflow

Follow project instructions, conventions and host requirements. Inspect existing
work and, when resuming, check the latest handoff against the current revision.
Answer questions directly when no change is requested.

For changes, the main agent orchestrates, checks gates and presents decisions
to designated humans for approval. Only the orchestrator delegates. Assign
each step, including each review, to a separate fresh worker. Workers perform
only their assigned step.

In trusted Codex sessions, use the defaults in `.codex/config.toml` and
select workers by name from `.codex/agents/`. Respect tighter host limits.
Report unavailable workers, conflicting definitions and unsupported model
or reasoning settings. If the requested worker cannot be used, arrange a
manual separate-worker handoff or keep the step pending.

- Use `researcher` for focused investigations. Dispatch `planner` with the
  research instructions below even when separate research is available.
- Use `issue_writer` to draft plans and evidence updates for the work record.
- Use `complex_implementer` for elevated, critical or complex implementation
  and `implementer` for all other implementation.
- Use `verifier` for checks and `visual_verifier` for rendered output.
- Use `reviewer` for independent general review and a fresh
  `specialist_reviewer` for each required specialty. Use `synthesizer` to
  reconcile multiple reviews.
- Use `fixer` for fixes and `rechecker` for rechecks. Renew affected reviews.
- Use `publisher` only for the specific publication a human explicitly
  approved. Keep publication pending if approval is missing, denied or stale.

Use concise Markdown. Dispatch with `templates/dispatch.md` or specify the role,
task, inputs, constraints and completion criteria. Use `templates/handoff.md`
for replies or require status (Completed, Blocked or Needs decision), results,
current evidence and outstanding items.

### Documentation and work records

Keep current project instructions, constraints and reusable guidance in the
repository, including useful architecture decision records, migration guides,
changelogs and explicitly requested deliverables. By default, keep task-specific
audit reports, test snapshots and review summaries out of the working tree.

Record research findings, decisions and rationale, audit results, verification
outcomes and review summaries on the corresponding GitHub issue, including the
reviewed commit SHA and links to supporting evidence where applicable. An issue
comment is sufficient. Cross-link the issue and pull request. Keep native
reviews and approvals on the pull request and link them from the issue. Without
GitHub, use the existing work record. Existing human approval requirements
apply to publication.

Review changed documentation for stale snapshots and broken references. Before
removing a historical report, verify that its evidence is accessible from the
work record, preserve any guidance still needed and update affected links.
Flag the proposed removal and keep it pending if the evidence is inaccessible.

### Plan

Whether using the dispatch template or dispatching directly, explicitly instruct
every planning sub-agent to search for relevant industry best practices and
consult official documentation or other relevant resources before proposing a
plan. Prefer primary sources, especially official documentation and
specifications for the versions in use. Scale research depth to complexity, risk
and uncertainty. A focused check of one authoritative source may suffice for
routine changes.

Require the planning handoff to identify sources consulted, explain how findings
apply to the project and distinguish documented findings, local experimental
evidence (if any) and recommendations. For material decisions, the handoff must
compare reasonable alternatives and explain trade-offs, compatibility
constraints and the rationale for the recommendation. If research is blocked or
no relevant guidance is found, the handoff must report the gap and flag
unsupported assumptions as unverified. Project rules, host restrictions and
human approval requirements still apply.

Before implementation, record a plan in the remote GitHub issue or, without
GitHub, the existing work record. Use `.github/ISSUE_TEMPLATE/task.md` when
available. Include scope, stories (US), testable criteria (AC), relevant failure
cases, applicable invariants (INV), stable IDs, risk rationale, steps, checks,
reviews and human decisions.
Assess impact and reversibility, and select the highest applicable risk level.

| Risk | Change | Minimum verification and review |
| --- | --- | --- |
| Lightweight | Small, reversible change preserving behavior and authority | Targeted checks and self-review |
| Standard | Bounded, compatible behavior change or substantial refactor | Relevant tests and one fresh independent reviewer |
| Elevated | Breaking change, operational impact or change in authority | Full check suite, one fresh independent reviewer plus relevant specialists, migration and rollback assessment |
| Critical | Irreversible change or severe impact | Elevated requirements, independent verification and explicit human approval before action |

Self-review, mandatory project checks and stronger project requirements apply
at every level. Obtain human approval of the direction and plan before
breaking, high-impact or hard-to-reverse changes. Pause for a human decision
when scope or authority is unclear or materially changes.

For every agreed change to the plan, scope, user stories or acceptance criteria,
including minor edits, obtain explicit human publication approval and update the
existing remote GitHub issue before proceeding. If approval is missing or the
update fails or cannot be confirmed, keep work pending and report the blocker.
A local draft or pull request alone leaves this gate pending. Without GitHub,
update the existing work record before proceeding.

### Implement

Name issue branches `<issue-id>-<issue-slug>` using the unpadded numeric issue
ID and a lowercase kebab-case slug, without a provider prefix (for example,
`12-document-cli-help`).

Use test-driven development (TDD) for new behavior and bug fixes. Write one
test through a public interface and confirm it fails for the expected reason.
Make the smallest change that passes the test, then refactor with tests green.
Repeat for each behavior. Keep tests deterministic and independent. Record
the failing and passing results in the issue or explain any exception there.

Before handoff, run the required checks from the repository root.

- Run `./scripts/check-static.sh` for ESLint, Prettier, strict TypeScript,
  Ruff lint and formatting, strict mypy and Pylint. For Python alone, run
  `uv run --locked mypy app tests ../scripts/pylint_plugins` from `backend/`
  alongside the [Ruff and plugin-enabled Pylint commands](README.md#check-one-stack).
- Run `./scripts/test-unit.sh` for Vitest and pytest, including the Pylint
  plugin's CLI tests.
- For changes affecting the browser, API integration or browser tests, also
  run `./scripts/test-browser.sh`. See the [browser setup](README.md#browser-tests)
  and record the seed for any failure.

Rerun affected checks after edits. Record commands, results and the reviewed
revision in the pull request or work record. Keep work pending if any required
check fails or has not run.

Preserve behavior outside scope. Verify successful behavior and relevant failure
cases and self-review every AC and applicable INV against current evidence.
Return to planning for material scope or risk changes. Link the plan and record
changes, deviations, story-to-criterion mapping and verification in the pull
request or existing work record using `.github/pull_request_template.md` when
available. Record material decisions in the plan.

### Review and handoff

Apply [Google's code review standard](https://google.github.io/eng-practices/review/reviewer/standard.html).
Favor approval when the change improves overall code health and meets the
review requirements. Personal preferences and optional polish never block
approval. Accept the author's choice among equally sound designs.

1. Start with the purpose and design. [Read the full diff in context](https://google.github.io/eng-practices/review/reviewer/navigate.html),
   including how the changed code interacts with its callers.
2. [Check behavior and maintainability](https://google.github.io/eng-practices/review/reviewer/looking-for.html).
   Look for regressions, unnecessary complexity and speculative abstractions.
   Check whether tests would catch the relevant failures. Assess naming,
   comments, style and documentation for clarity and accuracy.
3. [Give respectful feedback](https://google.github.io/eng-practices/review/reviewer/comments.html)
   about the code. Explain the impact and suggest a remedy. Mark minor
   suggestions as advisory nits. Resolve disagreements using evidence,
   project conventions and engineering principles. Record the decision
   and rationale in the issue or pull request.

Give reviewers the agreed criteria, actual diff, revision and evidence. Use
`templates/review.md` or report the reviewed revision, verdict, current
AC/INV evidence (pass, fail or unverified), blocking and advisory findings
with remedies and dispositions. Keep independent reviews separate from
implementer self-review and use a separate synthesis worker to reconcile
findings when several reviewers are required.

Reassess risk from the final diff. Record risk and rationale changes, required
and completed reviews, verdicts, findings, gaps, decisions and approvals against
the reviewed revision in the work record. Retain the agreed minimum checks and
reviews, meet new risk requirements and renew checks, reviews and approvals
affected by edits. Missing or stale evidence is unverified. Keep work pending
until required evidence, checks, reviews, human decisions and blocking findings
are resolved. Report the blocker and resolution.

Obtain explicit human approval before irreversible actions or publication.
Merge through the established process after required checks and reviews pass
and a human explicitly approves the current reviewed revision.

For GitHub pull requests, before merge compare the PR base with the repository's
current default branch. Check GitHub's recognized closing issues against the
intended set, including an empty set when the PR only references issues. Inspect
GitHub's closing-issue links, for example with
`gh pr view <pr> --json baseRefName,closingIssuesReferences`. Matching keywords
in the PR body alone is insufficient. If required evidence is unavailable,
closures are missing or unexpected, or closures are intended on a non-default
base, report the problem. Keep merge pending until it is resolved and the checks
pass on recheck.

After merge, confirm each intended issue is closed on GitHub and record the
outcome in the work record before reporting completion. Report any open or
unverifiable issue and keep completion pending.
