# Preview the storyboard locally

For a quick comparison, open [index.html](index.html) in a browser.
Only the three layout links are interactive. To explore the design with
Codex, import a copy into a local Open Design project.

## Start Open Design

Use a separate terminal with npm and the Codex CLI on your path. Run the
following from the Documents Generator root. If you already have a sibling
Open Design checkout, skip the clone and checkout commands. The pinned
[quickstart](https://github.com/nexu-io/open-design/blob/5898d2fe6b4fe3696dac5b813a52a2ddeabbff45/QUICKSTART.md)
describes the supported toolchain. Keep the application terminal unchanged.

```sh
git clone https://github.com/nexu-io/open-design.git ../open-design
git -C ../open-design checkout --detach 5898d2fe6b4fe3696dac5b813a52a2ddeabbff45
```

```sh
tools="$HOME/.cache/documents-generator-open-design"
npm install --prefix "$tools" node@24.24.0 pnpm@10.33.2
export PATH="$tools/node_modules/.bin:$PATH"
codex --version
(cd ../open-design && pnpm install --frozen-lockfile && pnpm tools-dev start web)
```

Open the web URL printed by the launcher, usually
[localhost](http://127.0.0.1:7456/). In **Models & providers → Local CLI**,
look for **Codex CLI**. If missing, check that the terminal launching Open
Design can run `codex --version`, then rescan. Use the printed daemon port
in place of 7457 below if it differs.

## Compare with the bundled Shadcn kit

Open `../open-design/design-systems/shadcn/components.html` in a browser.
Use `components.manifest.json` beside it to find the button, input and card
examples. The [project design brief](../../DESIGN.md#opendesign-and-shadcnui)
maps those examples to the app's theme. The isolated HTML already includes
the adapted styles. Loading the kit's `tokens.css` over them would change
the meaning of `--accent`.

## Import the example

In the same terminal, create a separate folder for the example. Open Design
can edit an imported folder directly. Keep this copy for as long as you use
the project. Repeat only when you want a new independent copy.

```sh
export OD_DAEMON_URL=http://127.0.0.1:7457
sample=$(mktemp -d "$tools/storyboard.XXXXXXXX")
cp docs/design/index.html docs/design/gallery.png DESIGN.md docs/design/README.md "$sample/"
node ../open-design/apps/daemon/dist/cli.js project import-folder "$sample" \
  --name 'Documents Generator · Templates'
```

Open **Documents Generator · Templates** in Open Design and select
`index.html`. To open the HTML directly, substitute the printed project ID
in `http://127.0.0.1:7456/api/projects/PROJECT_ID/raw/index.html`.
Append `#b` to the HTML URL to open the selected Gallery example. Try
**Library**, **Gallery** and **Split view**. Each should show Invoice,
Quotation and Contract. Previewing the copy requires no model request.

To explore the selected Gallery layout with Codex, select **Codex CLI** and
use the [storyboard prompt](README.md#open-design-prototype-prompt).
Refer to `README.md`, `DESIGN.md` and `index.html` in the imported folder.
Use synthetic content only. Sending a prompt uses your configured Codex
account. Review any resulting edits in the copy before bringing them back.

To stop the managed runtimes when finished, run
`(cd ../open-design && pnpm tools-dev stop)` in the same terminal.
