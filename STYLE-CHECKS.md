# Google style checks

Baseline `5c4ab6c` includes local, untracked frontend, backend and ignore files.
This local record follows the repository task and pull request templates.

## User stories

- **US-1** As a contributor, I want reproducible Google-style checks for both
  languages so that I can catch violations before submission.

## Acceptance criteria

US-1 covers all four criteria.

- [x] **AC-1** TypeScript and TSX lint and formatting cover application and
  Vite code. Reject formatting drift, default application exports, missing
  type-only imports and explicit `any`. Preserve Vite's default export.
- [x] **AC-2** Python lint and formatting enforce Google docstring conventions,
  naming, import sorting, annotations and four-space indentation. Reject
  representative formatting, docstring and missing annotation violations.
- [x] **AC-3** Document locked installations, non-writing checks, scope and
  manual judgment required. Repeat runs pass on current sources and fail
  with nonzero status on representative violations.
- [x] **AC-4** The implementation instructions in `AGENTS.md` require
  `./check.sh` from the repository root before handoff, a rerun after
  relevant edits and a recorded result for the reviewed revision.

## Invariants

- [x] **INV-1** Preserve strict TypeScript, build, API contract, UI behavior
  and supported runtimes. Preserve the user's untracked work.

## Scope and plan

Standard risk. Local development checks change contributor feedback and
are reversible by reverting only tooling, documentation and style edits.
No runtime migration, deployment or publication.

1. Configure locked frontend lint and format tools and strengthen Ruff.
2. Resolve violations without behavior changes. Document checks and limits.
3. Update the implementation workflow. Compare its mandatory command and
   evidence requirements with the script, README and verification record.
4. Run locked checks twice, frontend build, isolated failing samples and
   inspect source changes against the baseline.
5. Record self-review, fresh verification and one independent review.
   Recheck affected evidence after fixes.

## Decisions and review

The user requested mandatory linter use during implementation. Require both
ESLint and Ruff through the shared script. Failed or missing checks keep
the work pending.

Follow AGENTS.md for language-specific conventions. No additional human
decision for local work. Publication requires separate approval.

ESLint 9.39.5 and typescript-eslint 8.55.0 preserve the declared Node range
according to package metadata. npm warns that ESLint 9 is unsupported.
Runtime verification covered Node 22.22.0 only.

## Verification and handoff

Reviewed workspace SHA-256, including untracked sources and excluding this record,
was `03c5b4f03161c42833fe4d6cac39a701999163b4ad168c72069404e2a61283c5`.

```sh
git ls-files -co --exclude-standard | grep -v '^STYLE-CHECKS.md$' | LC_ALL=C sort | xargs sha256sum | sha256sum
```

Implementer self-reviews and fresh verification by `/root/verify` passed.
Isolated invalid samples exited 1.

| ID | Result | Evidence |
| --- | --- | --- |
| AC-1 | Pass | ESLint rejected default app exports, missing type imports and explicit `any`. Prettier rejected formatting drift. Vite passed. |
| AC-2 | Pass | Ruff rejected incorrect indentation, naming, import order, malformed docstrings and missing annotations. |
| AC-3 | Pass | Offline `npm ci` passed in a temporary copy after escalation. `uv sync --locked` passed. Root `./check.sh` passed twice with a writable uv cache and identical source hashes. README documents scope and limits. |
| AC-4 | Pass | The [implementation workflow](AGENTS.md#implement) mandates both linters, reruns and revision-specific evidence. |
| INV-1 | Pass | Production build, API health response and schema, and `git diff --check` passed. Baseline comparison confirmed unchanged strict settings and only line wrapping in application code. |

Final risk remains Standard. The changes are reversible and affect local
development checks. The required independent reviewer `/root/review` passed
all criteria and the invariant on this revision with no blocking or advisory
findings. No outstanding local decisions or checks. Nothing was published.
