# Repository guidelines

## GitHub workflow

Use the GitHub CLI (`gh`) for GitHub operations. Every change to `main` must have
a GitHub issue and go through a linked pull request. Keep commits on the issue
branch and merge through the pull request on GitHub.

1. Open a GitHub issue before starting implementation. Give it a title that
   describes the outcome and include these sections.
   - **User stories**. State who needs the change, what they want to do, and why.
     Use the form `As a [role], I want [goal] so that [benefit]`. Keep each story
     at the level of the user's goal. [Atlassian user stories](https://www.atlassian.com/agile/project-management/user-stories)
   - **Acceptance criteria**. Use a checklist of observable, testable outcomes
     that show each story is satisfied. Include relevant failure cases.
     [Atlassian acceptance criteria](https://www.atlassian.com/work-management/project-management/acceptance-criteria)
2. Create a branch from `main` for the issue. Keep the changes
   within the issue's scope and verify them against its acceptance criteria.
3. Open a GitHub pull request against `main`. Include `Closes #123` with the
   actual issue number, summarize the changes, and record the checks run and any
   criteria still unverified.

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
  indentation, type annotations, and Google-style docstrings.
  [Google Python Style Guide](https://google.github.io/styleguide/pyguide.html)

## Agent workflow

Follow project instructions, conventions and host requirements. Inspect existing
work and, when resuming, check the latest handoff against the current revision.
Answer questions directly when no change is requested.

For changes, the main agent orchestrates. Delegate planning, implementation,
verification, each review, fixes, rechecks, synthesis and publication to
separate fresh workers. Workers perform only their assigned step. The orchestrator
checks gates and presents decisions to designated humans for approval. If
sub-agents are unavailable, arrange manual separate-worker handoffs or keep the
step pending.

Use concise Markdown. Dispatch with `templates/dispatch.md` or specify the role,
task, inputs, constraints and completion criteria. Use `templates/handoff.md`
for replies or require status (Completed, Blocked or Needs decision), results,
current evidence and outstanding items.

### Plan

Before implementation, record a plan in the issue or existing work record using
`.github/ISSUE_TEMPLATE/task.md` when available. Include scope, stories (US),
testable criteria (AC), relevant failure cases, applicable invariants (INV),
stable IDs, risk rationale, steps, checks, reviews and human decisions.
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

### Implement

Preserve behavior outside scope. Verify successful behavior and relevant failure
cases and self-review every AC and applicable INV against current evidence.
Return to planning for material scope or risk changes. Link the plan and record
changes, deviations, story-to-criterion mapping and verification in the pull
request or existing work record using `.github/pull_request_template.md` when
available. Record material decisions in the plan.

### Review and handoff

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

## License for Workflow Kit guidance and templates

MIT License

Copyright (c) 2026 Workflow Kit contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
