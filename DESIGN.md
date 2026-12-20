# Documents Generator

> Category: Productivity & SaaS

**Draft for [issue #15](https://github.com/patrickmediodia/document-generator/issues/15).**
Use this as a design brief in Open Design. The owner selected
[B · Gallery](docs/design/index.html#b) from the Templates comparison as
the example for exploring Open Design's capabilities. The
[storyboard](docs/design/README.md) and
[page brief](templates/page-design.md) define what each screen should demonstrate.

## Visual direction

Make it easy to distinguish the workspace from the document that will leave it.
Use quiet, neutral controls around a legible sheet of paper. Let the template
name and its content identify it. Keep branding inside sample documents so a
change of template never changes the surrounding controls.

## OpenDesign and shadcn/ui

Use the [OpenDesign Shadcn kit](https://github.com/nexu-io/open-design/tree/5898d2fe6b4fe3696dac5b813a52a2ddeabbff45/design-systems/shadcn)
as a reference for button, input and card patterns. The static comparison
adapts those patterns in HTML and CSS. The React app uses the
[project configuration](frontend/components.json) and shared components.
Keep New York styling, a Neutral base and Lucide icons in both.

The kit uses `--accent` for its primary button. In this project, use
`--primary` with `--primary-foreground` for that button. Reserve
`--accent` with `--accent-foreground` for selection and hover, `--ring`
for keyboard focus and `--muted-foreground` for metadata. Preserve these
roles when adapting a kit example.

## Color and themes

[Theme variables](frontend/src/styles.css) govern the interface. Follow the
system color preference. These pairs describe the current palette for a
standalone preview.

| Role | Tokens | Light | Dark |
| --- | --- | --- | --- |
| Workspace and text | `--background`, `--foreground` | #fafafa, #171717 | #171717, #fafafa |
| Raised surface and text | `--card`, `--card-foreground` | #ffffff, #171717 | #262626, #fafafa |
| Main action and label | `--primary`, `--primary-foreground` | #262626, #fafafa | #f5f5f5, #171717 |
| Selection and label | `--accent`, `--accent-foreground` | #f5f5f5, #171717 | #404040, #fafafa |
| Subtle fill and text | `--muted`, `--muted-foreground` | #f5f5f5, #525252 | #404040, #d4d4d4 |
| Divider and input edge | `--border`, `--input` | #e5e5e5, #d4d4d4 | #404040, #525252 |
| Focus and error | `--ring`, `--destructive` | #737373, #b91c1c | #a3a3a3, #f87171 |

Keep the printable sheet white with dark ink in both themes. Place labels,
zoom controls and status messages outside its boundary.

## Type and numbers

Use the system sans-serif stack for the workspace. Start with a semibold
24px page title, increasing to 30px on wide screens. Use 16px for input,
14px for labels and rows, and 12px for supporting metadata. Align amounts
to the right with tabular figures and show the currency. Preserve document
typography when switching between thumbnail and preview.

## Spacing and surfaces

Use a 4px step. Allow 8px between related items, 16px between fields and
24px between groups. Begin with 16px page gutters on mobile and 24px on
desktop. Use the 0.625rem base radius for selected rows (lg), subtract
2px for controls (md) and add 4px for cards (xl).
Separate rows with rules and reserve subtle shadows for raised surfaces.

## Navigation and layout

Name the current task in one heading. Keep the selected template visible
through entry and preview. Provide a clear route back to edit without
retyping. In narrow views, put actions in reading order, wrap long names,
stack fields and move secondary metadata below the name. Fit the document to
the available width and allow closer inspection without widening the page.

## Components and interaction

Use [shared shadcn components](frontend/src/components/ui/) in application
work. The existing Card fits a single grouped surface. Use semantic tables for
comparable records and labeled fields for data entry. Give the next action
the strongest contrast. Pair selection with a check or explicit text.
Keep the primary action in the same place while a request is pending and
guard against repeat submissions.

## Accessibility and feedback

Use native links for destinations and buttons for actions. Provide a visible
focus ring, logical tab order and accessible names for icon controls.
Announce changing status politely. Associate each validation message with
its field and focus the first invalid field on submission. Use text alongside
error color. Keep an accessible text equivalent of preview content available
when displaying an image.

## Writing

Use sentence case and specific verbs such as “Edit details” and “Retry”.
State what happened and how to recover. For example, “Preview unavailable.
Your details are still here. Try again.” Label simulated export explicitly
and never imply that a file was saved.
