# Storyboard a document

[Compare the layouts](index.html) · [Gallery example](index.html#b) · [Local setup](setup.md) ·
[Design language](../../DESIGN.md) · [Blank page brief](../../templates/page-design.md) ·
[Issue #15](https://github.com/patrickmediodia/document-generator/issues/15)

**Proposed journey.** A studio operator needs to check and correct an invoice
before sending it. The production [app](../../frontend/src/app.tsx) currently
shows API connection status. The comparison is a static design exercise.
All sample data is fictional and export is simulated.

## Sitemap

```mermaid
flowchart LR
    T["P1 Templates"] -->|Use template| E["P2 Enter details"]
    E -->|Preview| P["P3 Preview"]
    P -->|Edit details| E
    P -->|Simulate export| S["P4 Export result"]
    S -->|Review| P
    S -->|Start another| T
```

These are views in a prototype. Export result can appear within Preview.

## Compare layouts

Use the same task in all three versions. Find Invoice, check its page
count and identify how to start. Then compare it with Contract.

| Reference | What to look for | Trade-off to test |
| --- | --- | --- |
| A · Library | Scan names, page counts and field counts together. | Can a user recognize the right template by name alone? |
| B · Gallery | Recognize the shape of each document from a miniature. | How much scrolling is needed on a phone? |
| C · Split view | Inspect the selected document before starting. | Is the connection between selection and action clear on a narrow screen? |

**Owner decision.** The owner selected [B · Gallery](index.html#b) as the
prototype example to explore what Open Design can do. The page remains a
static comparison, and the interactive P1–P4 journey is proposed work.

![Gallery reference showing the three sample documents](gallery.png)

## Page briefs

### P1 · Templates

Enter on first visit or after **Start another**. Show Invoice (6 fields,
1 page), Quotation (5 fields, 1 page) and Contract (8 fields, 2 pages).

- **P1-A1** Search templates by name. A query of “memo” shows no matches.
  Clear search restores the list and returns focus to the search field.
- **P1-A2** Choose a template and activate **Use template** to carry its
  name and fields into P2.
- During loading, announce progress. For a failed load, offer **Retry**.
  If the library is genuinely empty, explain that a template is needed
  and offer **Load samples** in the prototype.

### P2 · Enter details

Enter from P1 with the selected fields or from P3 with prior values.
For Invoice, use Studio Alba as sender, Cedar Works as recipient, INV-024
as number, a date and two USD amounts for Design and Research.

- **P2-A1** Enter or correct values. Show a calculated total as amounts change.
- **P2-A2** Choose **Preview**. An empty recipient or negative amount keeps
  the user on P2, preserves other values and focuses the first error.
  Valid input opens P3. A failed preview request offers **Retry** with the
  same values.

### P3 · Preview

Enter from P2 or P4. Display the current document and page count. Check
the recipient, number and total against the form.

- **P3-A1** Choose **Edit details** to return to P2. Preview again to
  replace the old values with the corrections.
- **P3-A2** Choose **Simulate export**. Announce progress and prevent
  duplicate actions. On failure keep the preview and offer **Retry**.
  On success show P4.

### P4 · Export result

Enter after successful simulation. Show “Export simulated. No file was
created.” Announce the result and identify the document.

- **P4-A1** **Review** returns to P3 with all values intact.
- **P4-A2** **Start another** clears the sample draft and returns to P1.

## Open Design prototype prompt

Supply the Gallery reference, this brief and `DESIGN.md` as project context.
Use the following prompt in the isolated workspace.

> Build a local, clickable prototype of P1–P4 using the B · Gallery layout
> in `index.html#b`. Reuse the OpenDesign Shadcn patterns adapted in `index.html`.
> Follow `DESIGN.md` for New York styling, Neutral theme tokens and Lucide
> icons. Keep template branding inside the paper preview.
> Keep the app and API untouched. Use synthetic data in memory.
> Start with Invoice, Design USD 1,200 and Research USD 300. Let me clear
> the recipient, correct it to Cedar Works, preview USD 1,500, then change
> Research to USD 350 and confirm USD 1,550 before simulating export.
> Include separate demo controls for loading, empty and failed requests.
> Let me retry without losing edits. Make the journey usable with the
> keyboard, in both themes and at phone and desktop widths. Keep document
> contents local. Do not send, save or download a real document.
