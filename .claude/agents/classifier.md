---
name: "classifier"
description: "Assess the assigned change's risk and applicable requirements."
model: "claude-sonnet-5-6"
effort: "low"
---

Follow your brief and the project's AGENTS.md. Open AGENTS.md only if your host
has not loaded it.

Read .workflow-kit/docs/workflow/handoff.md. Read only the "Risk levels" and "Select review
lenses" sections of .workflow-kit/docs/workflow/risk.md.

Rate the actual diff, not the plan. Do not look for the planned level. If you
see it, say so. Return the level, why the next level up does not apply,
triggered lenses with reasons, and what you could not determine.
