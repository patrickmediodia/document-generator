# Development

The app uses React with [Fluent UI](https://storybooks.fluentui.dev/react/) and a
Python API built with [FastAPI](https://fastapi.tiangolo.com/).

## Run from source

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) and
[Node.js](https://nodejs.org/) 22.19 or later. Start the API
in one terminal.

```sh
cd backend/api
uv python install 3.14
uv sync --locked
uv run --locked uvicorn app.main:app --reload --host 127.0.0.1 --port 8000 --limit-concurrency 400
```

Start the app in a second terminal, then open <http://localhost:5173>.

```sh
cd frontend
npm ci
npm run dev
```

Keep the app private to this computer with sign-in off. See
[the data directory](../user-guide/templates.md#data-directory) for storage
settings. Before [deleting all templates](../user-guide/templates.md#deleting),
stop the app.

The browser tests have packages of their own, which the static checks need as
well. They use the page's tools, so install the page's first.

```sh
(cd tests/e2e && npm ci)
```

## The app's name

The name is written in [`app-name.json`](../../frontend/src/app-name.json), and
the page and the tests read it from there. To rename the app, change it there
and in the README's heading, then retake the pictures that show it.
[`check_app_name.py`](../../scripts/ci/check_app_name.py) fails when the name is
written anywhere else.

## Frontend folders

The structure follows
[Bulletproof React](https://github.com/alan2207/bulletproof-react/blob/master/docs/project-structure.md),
using only the folders the app needs.

```text
frontend/
  eslint/           lint rules and their tests
  openapi/          settings for Hey API and Redocly
  src/
    main.tsx        starts the app
    app-name.json   the app's name
    app/            theme, app bar, error page, router, form drawer and the
                    client that keeps the server's data
    routes/         page addresses, titles and data loaders
    routeTree.gen.ts generated from routes/ by the Vite plugin
    features/       one folder for each feature, with its requests
      templates/    shared lists, requests and restore
        gallery/    page, search, cards, table, preview dialog and delete
        upload/     button, drag and drop, file checks, progress
        recycle-bin/ page loaded when first opened, rows and permanent deletion
        messages/   gallery and recycle bin messages
      form/         one template's form and the answers put in it
        fields/     the control for each kind of field
        download/   drawer footer, its messages and dialogs, saving the file
    components/     what more than one part of the app uses
    lib/            shared code without React, such as the client's settings and
                    checks of template IDs
    api/            types, client, queries and answer checks generated from
                    openapi.yaml
```

- Inside a large feature, make a folder for each thing a person does or sees,
  such as the recycle bin. Do not group code by kind, such as hooks or data.
- Put a file in the folder it is about. If several folders use it and it belongs
  to none of them, put it directly in the feature.
- Put code that several features use in `components/`, or in `lib/` if it uses
  no React.
- If a short file has only one reader, move its code there unless the reader
  cannot export it or the router needs a separate file.
- Features do not import from each other. `app/` connects them.
- `routes/` connects pages to addresses. `app/` keeps the drawer mounted until
  it slides away. It loads the form and its recycle bin messages together when
  a form first opens.
- `components/` and `lib/` never import from a feature or from `app/`.
- The generated client is set up in `lib/api-config.ts`: the address, the time
  limit, and the failure that a request throws. Only `lib/` changes it. Read the
  failure with `failureOf` from `lib/api-failure.ts`, whatever type the
  generated code gives the error. A request that takes longer than 10 seconds
  passes `fetch: fetchWithin(...)`.
- Features call the generated functions in `api/sdk.gen`, and nothing else sends
  a request.
- Load and change the server's data with
  [TanStack Query](https://tanstack.com/query/latest/docs/framework/react/overview).
  Make a query from the generated options in `api/@tanstack/`, and add a
  `select`. The gallery's and the recycle bin's are in
  `features/templates/template-lists.ts`, with the edits that show a change at
  once.
- Write a change with `useMutation`, not with generated mutations or keys, which
  would hold what is sent. Ask for both lists again in `onSettled`, also after a
  failure. Put what must also happen after the page is left in `useMutation`,
  not in the callbacks of `mutate`.
- Before you write a hook, look at React, Fluent UI, the browser and the
  libraries that the app uses. Write one only for what none of them does.
- Import files directly, without `index.ts` files that re-export others.
- Add a folder only when it has something to hold.
- Keep tests in the folder of the code they cover, including lint tests in
  `frontend/eslint/`. Tests of several features together go in `app/`.
  Browser tests are in [`tests/e2e/`](../../tests/e2e).

ESLint enforces the import rules.

### Add a form field or a check

Keep answers in [React Hook Form](https://react-hook-form.com/docs) inside
`features/form/`. Omit HTML `name` attributes to discourage autofill.
Never store answers in the browser or load the form developer tools.

For a new field type, [define the API first](http-api.md).

1. Set `start` in [form-template.ts](../../frontend/src/features/form/form-template.ts).
   Use generated names like `f0`. Dots and brackets in Word IDs would create
   nested values. Keep the IDs for the API.
2. In [form-field.tsx](../../frontend/src/features/form/fields/form-field.tsx),
   pass `value`, `onChange`, `onBlur` and `ref` from
   [useController](https://react-hook-form.com/docs/usecontroller) to the Fluent control.
3. Check how [answers.ts](../../frontend/src/features/form/answers.ts) sends cleared values.

For a new check, return a message or `undefined` from `problemOf` in
[answer-checks.ts](../../frontend/src/features/form/answer-checks.ts).
Unchanged template values always pass. Blanks listed by `blankFields` need
confirmation. A partial date (`null`) blocks the download.

Test defaults, edits and clearing. Wait for validation before checking messages
and focus at each limit. In a browser, check keyboard use and the downloaded file.

### Add a message

1. Describe the event with a [`Message`](../../frontend/src/components/message.ts)
   in `describe-upload.ts`, `describe-change.ts` or `describe-outcome.ts`.
   Share template wording in [`template-words.ts`](../../frontend/src/lib/template-words.ts).
   Use `isolated` for names and keep server text as sent.
2. Give each button a label and either a typed `link` or a `does` value.
   Handle the action on the page that shows the message. Keep callbacks and
   form answers out of the message.
3. Show it through [`MessageArea`](../../frontend/src/components/message-area.tsx).
   Call `show` from `useLatestMessage` when the action ends. For “Show template”,
   call `replace` with the original ID so a late reply cannot replace a newer
   message. Move focus before dismissal. Keep messages until they no longer apply.
4. Test the words, actions, focus and announcement. Check both narrow and wide
   windows because the button order changes when a message wraps.

### Add a page

1. Start Vite with `npm run dev` in `frontend/`. Add a
   [file route](https://tanstack.com/router/latest/docs/routing/file-based-routing)
   in `src/routes/`. Use `recycle-bin.tsx` as an example. Pages that keep the
   gallery behind the form belong under `_library/`.
2. Export only `Route`. Give the page its title in `head`. Keep the component
   in `features/` or `app/` so Vite can split its code.
3. In the loader, start the feature's query with
   `void context.queryClient.query(options).catch(noop)`. Start lists on entry
   (`cause === 'enter'`). Let the page show loading and failures with `useQuery`.
4. Link with `AppLink` or `AppButton` from `components/app-links.tsx`. Pass
   `to="/templates/$templateId"` and `params={{templateId}}` for a form.
5. Run `npm run build` and commit `src/routeTree.gen.ts` with the route.

### Route rules

- Only `routes/`, `app/` and `components/` import TanStack Router.
- Keep answers out of addresses, history and browser storage.
- Hovering over a link loads only code.
- On entry the loader reuses lists up to five seconds old. If the code takes
  longer to arrive, the page still uses that result. Changes invalidate the
  lists, and returning to the tab refreshes a visible list.
- Read a fresh template once when a form opens, including when only the ID
  changes (`stay`). Leave the open form's data alone on same-ID updates.
- The form names the tab when its template arrives or changes name. Both can
  happen after the loader returns, so the form updates only the title element
  that its route supplied.
- The browser test script checks the generated tree against the commit.

## Check the code

CI runs each script in the first table for each pull request, so don't repeat a
full suite on your own computer. Before handoff, run the static checks and the tests of what
you changed, as the [project instructions](../../AGENTS.md#project-implementation-and-checks)
say. The scripts are there for reproducing a failure from CI.

Run them from the repository root. Repeat `npm ci` in `frontend/` or
`tests/e2e/`, or `uv sync --locked` in `backend/`, when the corresponding
lockfile changes.

| Command | Coverage | On your own computer |
| --- | --- | --- |
| `./scripts/check-static.sh` | ESLint, Knip, Prettier, strict TypeScript, Ruff (including targeted preview rules), Import Linter, strict mypy, Pylint, ShellCheck, shfmt, [Markdown link](#repository-checks), first-line, test-scope and API contract generation checks | Before every handoff |
| `./scripts/test-unit.sh` | Vitest and pytest, including checker regression tests and [random requests](#random-requests), with [coverage](#coverage) | Only the tests of what you changed, with the commands for [one stack](#check-one-stack) |
| `./scripts/test-browser.sh` | The production build, then Playwright with Chromium | Only the specs that the change affects, in Chromium |
| `./scripts/test-sign-in.sh` | [Sign-in with Dex](#sign-in-tests) in Chromium and Firefox | For changes to sign-in, on Linux with Docker |
| `./scripts/test-container.sh` | The [container](#container-checks): its build, limits, updates, logs and the main journey | With Podman, for changes to `docker/` or how the app starts and stops |
| `./scripts/test-converter.sh` | The [converter](#converter): builds its images and tests them in containers | With Podman, for changes to `backend/converter/` or its image |
| `./scripts/check-proofs.sh` | The Lean proof and its comparison with the app's [field code rule](verification.md). Needs Lean | For changes to `tests/proofs/` or the field rules, if Lean is installed |

CI's other steps are scripts too:

| Command | Coverage | On your own computer |
| --- | --- | --- |
| `./scripts/test-arm.sh` | The tests whose results depend on the processor, which CI runs on ARM | Runs on any processor, but checks only that one |
| `./scripts/test-damaged-files.sh` | 200,000 new [damaged files](verification.md#damaged-files), weekly | Set `DAMAGE_FILES` for fewer |
| `./scripts/ci/install-browsers.sh` | Downloads Playwright's browsers. `--system-packages` also installs what they need, with `sudo` | Name the browsers, such as `chromium` |
| `./scripts/ci/install-lean.sh` | Downloads and checks Lean | Name a folder, on Linux with an x86-64 processor |
| `./scripts/ci/find-changed-screenshots.sh` | Lists reference screenshots that differ from the commit | Runs as it is |

A `run:` step in a workflow is one command. Put more in a script. The shell
checker enforces this.

`install-browsers.sh` uses [`download.sh`](../../scripts/ci/download.sh), which
stops a download that takes over 3 minutes and tries it again. After three
attempts the job fails and names the download.

CI runs these scripts with locked dependencies. Stage
new files before running the static checks because the Markdown, shell and test-scope
checks use the Git-tracked file list.

CI's checks are named in groups:

| Check | What it runs |
| --- | --- |
| `Code / static` | `check-static.sh` |
| `Containers / app` | `test-container.sh` |
| `Containers / converter` | `test-converter.sh` and `bash tests/container/thumbnails/native.sh amd64` |
| `Security / code scan (actions)`, `(javascript-typescript)` and `(python)` | CodeQL |
| `Security / packages` | GitHub's dependency review |
| `Tests / arm` | `test-arm.sh` and `bash tests/container/thumbnails/native.sh arm64` |
| `Tests / browser 1`, `Tests / browser 2` | One [shard](#browser-tests) of `test-browser.sh` each |
| `Tests / browser` | Requires both shards to pass |
| `Tests / proofs` | `check-proofs.sh` |
| `Tests / sign-in Chromium`, `Tests / sign-in Firefox` | `test-sign-in.sh` in one browser each |
| `Tests / sign-in with Dex` | Requires both browsers to pass |
| `Tests / page` | `test-unit.sh page` |
| `Tests / backend 1`, `Tests / backend 2` | One shard of `test-unit.sh backend` each, as in `backend 1/2`, with [live pytest results](verification.md#find-a-pytest-case) |
| `Tests / unit` | Requires these three jobs, checks that the shards ran every backend test once and publishes [coverage](#coverage) |

Two of them run only on GitHub, for every pull request:

- **`Security / packages`** fails when a pull request adds a package with a known
  vulnerability rated high or critical, development tools included. The run's
  summary page lists them all, and its log only the first. Choose a fixed
  version. If there is none, ask the maintainer before allowing it.
- **`Security / code scan`** scans the code for security mistakes. It also runs
  after each merge, and weekly on `main`. Fix a finding, or dismiss a false alarm on GitHub with a
  written reason.

Lint fails on a function with a complexity over 8. In Python it also fails on
more than 30 statements, 12 branches, 6 returns or 5 arguments. The Python
rules and their exemptions are in
[`pyproject.toml`](../../backend/pyproject.toml), and the page's rules are in
[`frontend/eslint/`](../../frontend/eslint).

Keep Vitest tests (`*.test.ts`, `*.test.tsx`) beside the source in
`frontend/src/` or `frontend/eslint/`. Keep Playwright specs (`*.spec.ts`) in `tests/e2e/`.
Keep pytest test files in `backend/api/tests/`, `scripts/pylint_plugins/tests/`,
`scripts/ci/tests/` or `backend/converter/tests/`. Use pytest's `test_*.py` or `*_test.py` naming.
The test-scope guard rejects recognized test filenames outside these suite
directories or inside their default excluded directories.
Check actual test collection when changing runner settings or
adding new suites and keep this guard aligned with those changes.

The gate adopts the [Workflow Kit v0.4.0 contributor checks](https://github.com/patrickmediodia/workflow-kit/blob/b147e2b490ab84888e368e445827f9d5422060e9/docs/contributing.md#development-checks)
for ShellCheck, shfmt and selected Ruff preview rules. The shell checker lints
and compares formatting without running the scripts or workflow snippets. It
checks tracked shell files and Bash run steps in tracked GitHub Actions
workflows. Follow the
[project coding conventions](../../AGENTS.md#development-tooling) for manual review.
ShellCheck, shfmt, PyYAML and its typing stubs are development dependencies
pinned in `backend/uv.lock`.

Each `ruff check` run of the static checks has `--ignore-noqa`, so a comment that
turns off a lint rule, such as `noqa` or `ruff: disable`, cannot hide a fault.
Comments for import sorting (`isort`) and formatting (`fmt`, `yapf`) are not
covered. [A test](../../scripts/ci/tests/test_ruff_noqa.py) checks for the option.
Give a new run the option and a planted fault there. For Import Linter, add
a case to [the import tests](../../scripts/ci/tests/test_import_rules.py). They
plant forbidden imports in a copy of the backend and check that comments
cannot hide them.

### Kinds of tests

CI runs each of these on every pull request.

| Kind | Where | When else it runs | To repeat a failure |
| --- | --- | --- | --- |
| Example tests of the page and lint rules | `frontend/src/`, `frontend/eslint/` | `test-unit.sh` | Run the named file |
| Example tests of the backend, the Pylint plugin and the checkers | `backend/api/tests/`, `scripts/*/tests/` | `test-unit.sh`. CI's `Tests / arm` job repeats the checking and filling tests on ARM | Run the named test |
| [Property tests](verification.md) | `backend/api/tests/**/test_*_properties.py` | `test-unit.sh` | See [replay a failure](verification.md#replay-a-failure) |
| [Damaged files](verification.md#damaged-files) | `test_damaged_uploads.py` | `test-unit.sh`, and weekly with new numbers | Name the number that failed |
| [Random requests](#random-requests) | `test_random_requests.py` | `test-unit.sh` | [Run its test function](#random-requests) |
| [Lean comparison](verification.md) | `test_field_model.py`, `tests/proofs/` | `check-proofs.sh`, in the `Tests / proofs` job | See [replay a failure](verification.md#replay-a-failure) |
| [Browser tests](#browser-tests), with screenshots | `tests/e2e/` | `test-browser.sh` | [Give the seed](#failures) |
| [Sign-in tests](#sign-in-tests) | `tests/e2e/sign-in/` | `test-sign-in.sh` | Use the same script |
| [Container checks](#container-checks) | `tests/container/` | `test-container.sh` | Run the script |
| [Growth tests](performance.md#in-ci) | `backend/api/tests/word/test_word_growth.py` | `test-unit.sh` | Run the named test |
| [Converter tests](#converter) | `backend/converter/tests/` | `test-converter.sh` | Run the script |

[Speed at the app's real size](performance.md) is measured by hand, before a release.

### Tests on Postgres

[`test_database.py`](../../backend/api/tests/library/database/test_database.py) runs
the database's operations on SQLite and on Postgres. Without Postgres its
Postgres half is skipped, and in CI, where `CI` is set, it fails. Each of
CI's backend jobs starts one. To run it yourself, start a throwaway Postgres and
name it, in `backend/`:

```sh
docker run --rm -d --name docgen-test-postgres -e POSTGRES_PASSWORD=postgres -p 127.0.0.1:5432:5432 postgres:16
export DOCGEN_TEST_POSTGRES_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/postgres
uv run --locked python -m pytest api/tests/library/database
docker stop docgen-test-postgres
```

Each test works in a schema of its own, which it drops. `CI=true` in your
environment makes the run fail without Postgres. With Podman, use `podman` and
`docker.io/library/postgres:16`.

### Coverage

`test-unit.sh` also measures which lines and branches of the backend and the
page the tests run, including files that no test loads. It writes the reports
to `coverage/`: open `coverage/backend/html/index.html` or
`coverage/page/index.html`. Nothing fails on a percentage.

To run both suites in order, use `./scripts/test-unit.sh`. CI runs the page's
tests and the two shards of the backend's tests in parallel, with ten minutes
each. A test's shard follows from its name. Each job uploads its report with the
run attempt number. After all pass, `Tests / unit` checks the reports, combines
the backend's coverage, adds the totals to the run summary and uploads
`coverage`. GitHub keeps all four artifacts for seven days.

**Code that only a child process runs is not counted.** The app checks and
fills each document in a process of its own, so a line that only that path
reaches shows as not run. Browser, container and converter tests are not
counted either.

### Random requests

[`test_random_requests.py`](../../backend/api/tests/routers/test_random_requests.py) uses
[Schemathesis](https://schemathesis.readthedocs.io/) to make valid and invalid
requests from [`openapi.yaml`](../../openapi.yaml). It fails on a server error, or
on a status, content type or body that the contract does not have. A
[stand-in](../../backend/api/tests/helpers/server/converter_stand_in.py) takes the converter's place.
One template is stored, and each operation on it must succeed at least once.
No random upload is a valid Word file, so accepted uploads are covered by
[`test_api.py`](../../backend/api/tests/routers/test_api.py).

The requests are the same on every run of one commit. To repeat a failure, run
the test function that it names, in `backend/`. A function runs all of its
operations. The part in brackets cannot be given to pytest.

```sh
uv run --locked python -m pytest api/tests/routers/test_random_requests.py::test_random_request
uv run --locked python -m pytest api/tests/routers/test_random_requests.py::test_random_request_about_a_stored_template
```

A change to the contract, to the app's code or to a locked package may draw
other requests.

### Sign-in tests

On Linux with Docker, curl and the [source dependencies](#run-from-source),
keep ports 18556 and 18557 free. From the repository root run

```sh
./scripts/ci/install-browsers.sh chromium firefox
./scripts/test-sign-in.sh
```

Dex uses host networking and disposable accounts. The script starts the API
with a temporary library and the built page.
It runs both browsers without traces or screenshots. The regular browser
suite excludes these specs. For a manual check with a second provider, follow
the [authentik trial](../security/authentik.md#run-a-local-trial).

### Browser tests

The script builds the app, so a failed build stops it before any test. CI runs
the same script. Playwright has these projects:

| Project | What serves the page | Tests | Runs |
| --- | --- | --- | --- |
| `chromium` | FastAPI, with the build | All | Locally and in CI |
| `development` | Vite's development server | The main journey and the check on other origins | Locally and in CI |
| `firefox` | FastAPI, with the build | The main journey, closing a form, shown pages that stay and an early refusal | In CI |
| `development-firefox` | Vite's development server | An early refusal | In CI |
| `webkit` | FastAPI, with the build | The main journey | In CI |

Without arguments, the script runs what the last column says. Arguments go to
Playwright, and then every project runs unless you name one, for example
`./scripts/test-browser.sh journey --project=chromium`. Run the script rather
than Playwright itself, which would test whatever was built last.

To try Firefox, install it and pass `--project=firefox`. Playwright's WebKit
needs Ubuntu's libraries, so it may not start on other systems.

```sh
(cd tests/e2e && npx playwright install firefox)
./scripts/test-browser.sh --project=firefox
```

For PDFs, [`pdf.spec.ts`](../../tests/e2e/form/pdf.spec.ts) starts
[a stand-in](../../backend/api/tests/helpers/server/browser_converter.py) in the converter's place, so
the tests need neither LibreOffice nor a container. The stand-in refuses
picture requests. [Thumbnail tests](../../tests/e2e/gallery/thumbnail.spec.ts)
supply browser responses. Use the matched app and converters for end-to-end
measurements.

Keep ports `18000` and `15173` free for FastAPI and Vite. The tests delete every
template in their own data directory, `docgen-browser-tests` in the system's
temporary directory. They build their Word files in code. The tests need 1 GB
free where they put temporary files, as the app refuses uploads below that.
`TMPDIR` names another place. Install Chromium
on first use and after Playwright upgrades.

```sh
(cd tests/e2e && npx playwright install chromium --only-shell)
./scripts/test-browser.sh
```

CI runs the two shards and the separate Dex suite in the same
[Playwright image](../../scripts/ci/playwright.sh). After a Playwright upgrade,
update the Noble tag and digest together in that script. CI checks the tag
against the installed package before it [downloads](../../scripts/ci/download.sh)
the image. The [discovery check](../../scripts/ci/check-browser-shards.sh)
compares both shards with the full list and checks that one shard owns all
screenshot tests.

#### Page errors

A test fails on any console error or uncaught error that it does not expect,
and on anything that the page's content security policy blocks.
Import `test` from `helpers/library`, which lint enforces. When a test causes an error
on purpose, name it for that test or block. Each named error must also appear.

```ts
test.use(causesErrors(errorStatus(503), noAnswer));
```

#### Screenshots

[`screenshots.spec.ts`](../../tests/e2e/app/screenshots.spec.ts) compares the
gallery, also when empty or not loaded, the recycle bin, the form and their
dialogs with the images in
`tests/e2e/screenshots/`. Rendering differs between computers, so the
images come from CI and only CI compares them. A color may be off
by 1 of 255, and blue by up to 3. Nobody sees that, and it happens between CI's
computers.

If the shard that runs the screenshot tests fails, CI saves its results, then
makes a full set of Chromium images. If any differ from the commit, CI uploads
the set as `new-screenshots` for seven days. The failed check stays red.

After an intended visual change, or for a new
screenshot:

1. Replace the images with the ones from the failed run. The run's number is the
   one after `/runs/` in its address. The old images are removed only once the
   new ones have arrived.

   ```sh
   new="$(mktemp -d)" &&
     gh run download <run-id> --name new-screenshots --dir "$new/screenshots" &&
     rm -rf tests/e2e/screenshots &&
     mv "$new/screenshots" tests/e2e/
   ```

2. Look at every changed image, then commit them.
3. In the pull request, name each changed image and why it changed.

If images change twice without a code change, check whether the image or
its fonts changed.

#### Failures

Open the failed shard and find `BROWSER_SEED` in the log. CI keeps traces,
videos and screenshots for seven days in `browser-results-1` or
`browser-results-2`. Dex uploads no diagnostics. For example, to download
shard 2 and replay its tests with all three browsers installed, run

```sh
gh run download <run-id> --name browser-results-2
BROWSER_SEED=42 ./scripts/test-browser.sh --shard=2/2
```

Replay failures with the seed from the test title, for example
`BROWSER_SEED=42 ./scripts/test-browser.sh` (default seed `42`).

Copy screenshots, videos and traces from `tests/e2e/test-results/` before
rerunning. To view a trace, run `npx playwright show-trace test-results/<case>/trace.zip`
from `tests/e2e/` with the reported path.

### Container checks

The script needs Docker with Compose, or Podman with `docker-compose`, in both
cases Compose 2.35.0 or later, and the dependencies of the browser tests. It works on a Compose project of its own,
`documents-generator-test` on port 18080, and removes its containers, images and
data when it ends. It makes a PDF through the app and its converters, so the
first run also downloads LibreOffice. It does not start if that project already has data. Set
`DOCGEN_TEST_PROJECT` or `DOCGEN_TEST_PORT` to use others.

The first PDF is made right after a start on new volumes, before any other
start, because a later one can hide a fault of the first. The script also checks
that both sides of each converter's folder have `z`, which lets SELinux share
it. CI has no SELinux, so for a change to the volumes or mounts, run the script
also on a computer with SELinux enforcing. Compose's warning that a volume
"should not define `bind` option" is [harmless](../deployment/containers.md#install).

For the update check, `DOCGEN_BASE_REVISION` names the version to update from.
CI uses the pull request's base. Without it, or if that revision has no
container, the current commit is started from a second folder. An unknown
revision fails the check.

The script runs the browser journey with `DOCGEN_TEST_URL`. **A browser test
run with it deletes every template of the app that it names**, so never set it to
an app whose templates you want to keep.

On Podman, point the `docker` command at its socket:

```sh
DOCKER_HOST="unix://$XDG_RUNTIME_DIR/podman/podman.sock" DOCKER_BUILDKIT=0 \
  ./scripts/test-container.sh
```

### Check one stack

In `frontend/`, run `npm run check` and `npm test`. In `tests/e2e/`, run
`npm run check`. Use `npm run build` for
the production build.

Run only some tests by naming their files:

```sh
(cd frontend && npm test -- src/app)
(cd backend && uv run --locked python -m pytest api/tests/word/rules/test_field_rules.py)
./scripts/test-browser.sh journey --project=chromium
```

`test-unit.sh` runs pytest in 4 processes side by side. The pytest command above
runs one test after the other, which is easier to debug.

### Try the build

The API serves a build only when `DOCGEN_FRONTEND_DIR` names its folder. To try
one, run this in `backend/api/`, then open <http://127.0.0.1:8000>.

```sh
DOCGEN_FRONTEND_DIR=../../frontend/dist uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000 --limit-concurrency 400
```

The API's own pages, `/docs` and `/redoc`, are there only when the app serves no
build, as while developing.

The app does not start if the folder is missing or has no `index.html`. A
relative path starts from the folder where you run the command. Developing needs no build: use
[the two servers](#run-from-source).

### Repository checks

[`check-static.sh`](../../scripts/check-static.sh) holds the command of each static
check. [Import Linter](https://import-linter.readthedocs.io/) checks which
[backend folders](http-api.md#backend-layout) may import each other. Ruff also
checks imports in tests and scripts. Both tools read
[pyproject.toml](../../backend/pyproject.toml).

| Repository rule | Check |
| --- | --- |
| Keep inline ESLint directives out of JavaScript and TypeScript, even with a reason | Run `npm --prefix frontend run lint` and `npm --prefix tests/e2e run lint`. Stage new files before `./scripts/check-static.sh` so the [directive check](../../frontend/check-inline-config.ts) sees every tracked script, including ignored and generated files. Remove the directive and fix the fault. For generated code, fix the generator and regenerate. |
| Keep PDF.js in the [reader adapter](../../frontend/src/components/pdf-viewer/adapter.ts). Only the reader loads that adapter on demand. Only the adapter may import the core, viewer module, worker URL and viewer stylesheet from PDF.js. | Run `npm --prefix frontend run lint` and the [import tests](../../frontend/eslint/imports.test.ts). On upgrades, check that the [distributed notice](../../frontend/public/pdfjs-license.txt) still covers the assets in the build. |
| Reuse only verified inspection results. Keep answers and filled documents out of preview PDFs and thumbnails. | The backend jobs check [inspection reuse](../../backend/api/tests/processing/test_inspections.py) and [preview rendering](../../backend/api/tests/processing/test_gallery_render.py). |
| Show each template as uploaded, with its empty fields as boxes: export the PDF, then page one, from one copy. Enforce [both PNG limits](../deployment/gallery.md#if-preparation-stalls). | The backend jobs check [export order, deadline and eligibility](../../backend/api/tests/processing/test_thumbnail.py), [PNG framing](../../backend/api/tests/processing/pdf/test_png.py) and what the copy shows of [boxes](../../backend/api/tests/processing/test_gallery_boxes.py), [content controls](../../backend/api/tests/processing/test_gallery_copy.py) and [Word fields](../../backend/api/tests/processing/test_gallery_fields.py). |
| Reject missing, altered or substituted Draw packages. Compare first pages on white and colored paper. Check isolation, interruption, cleanup and rollback on both architectures. | `Containers / converter` (amd64) and `Tests / arm` (arm64) run the [Writer assessment](../../tests/container/thumbnails/native.sh). Use the matching command in [Check the code](#check-the-code) on a disposable Linux Docker host with Buildx, jq and dpkg-deb. The converter maintainer repeats both checks monthly and promptly after advisories, reviews the actual versions, licenses and notices, and rechecks before distribution. |
| Clean only owned gallery files. Reject stale work, hide binned PDFs and thumbnails and purge deleted ones. One failed job must preserve other publications and retry delays across restarts. | The backend jobs run [gallery recovery, mixed batches and retry checks](../../backend/api/tests/library/test_gallery.py) and [PNG recovery and deletion races](../../backend/api/tests/library/test_gallery_pictures.py). |
| Keep private gallery records, keys and ownership files out of library copies. Recover originals independently. | `Containers / app` checks [backup, emergency copy and restore](../../tests/container/container_checks/backups.py). |
| Read a stored PDF only on activation. Check its ETag before display and clear the reader on leaving the page or refusal. | Browser tests cover the [two requests](../../tests/e2e/app/journey.spec.ts) and [dismissal and retry](../../tests/e2e/gallery/preview.spec.ts). |
| With sign-in on, release previews and thumbnails only to the live session that asked, and limit them for each person and overall. Share transfer places and validate each file again before display. | The backend jobs check [access](../../backend/api/tests/authentication/test_access.py), [members' reads](../../backend/api/tests/authentication/test_stored_reads.py), [display checks](../../backend/api/tests/routers/test_preview.py) and [transfer cancellation](../../backend/api/tests/routers/test_preview_transfers.py). |
| Load at most two thumbnails per tab within 300 px of the viewport. Keep the wave while pending, respect reduced motion and show the icon on failure. | [Browser checks](../../tests/e2e/gallery/thumbnail.spec.ts) cover scrolling, cancellation, one retry on re-entry, focus and layout. [Loader tests](../../frontend/src/features/templates/gallery/load-thumbnail.test.ts) reject bad responses. |
| Send one filled request per save and require the selected file type. | [Browser download checks](../../tests/e2e/form/pdf.spec.ts) cover both formats. [Form API tests](../../frontend/src/features/form/form-api.test.ts) check the response before saving. |
| Give downloads priority over preview preparation through cleanup. | The backend jobs check [fill turns](../../backend/api/tests/processing/test_queue.py), [PDF turns](../../backend/api/tests/processing/pdf/test_pdf_queue.py) and [converter reuse](../../backend/api/tests/processing/pdf/test_pdf_converters.py). |
| Run each backend test in exactly one shard | [Shard tests](../../scripts/ci/tests/test_unit_shard.py) in `./scripts/test-unit.sh backend` and CI, and the [shard check](../../scripts/ci/check_unit_shards.py) in `Tests / unit` |
| Require both unit suites, valid reports and a combined upload | [Workflow tests](../../scripts/ci/tests/test_unit_workflow.py) and [report tests](../../scripts/ci/tests/test_coverage_summary.py) in `./scripts/test-unit.sh backend` and CI |
| Link to tracked files, images and headings | [Markdown checker](../../scripts/ci/check_markdown.py) in `./scripts/check-static.sh` and CI |
| Keep each procedure and limit in one guide, with warnings where readers act | Review the [guide index](../README.md) and follow the links |

Run the link check alone from the repository root with
`uv run --project backend --locked python scripts/ci/check_markdown.py`.
It parses tracked `.md` files offline with markdown-it-py, including tables,
skills and agent instructions. It skips code examples, external URLs and
installed Workflow Kit sources. Links into the kit still count.

If a link fails, stage the target or correct the path relative to the source
file. A leading slash starts at the repository root. For a Markdown heading,
copy its [GitHub anchor](https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax#section-links),
including any suffix such as `-1` for a repeated heading.

The unit tests check that Import Linter sees every Python file under
`api/app/` and `converter/`. Use names like `example.py` in these folders.
Import Linter skips names with extra dots, type stubs and notebooks.

Put converter code in `converter/converter_service/` or `converter/tests/`.
Give each Python folder under `api/app/` and `converter/converter_service/`
an `__init__.py`. Converter tests can use namespace packages without this file.
Once a folder has one, its Python subfolders need one too.

To run one of the checks, copy its lines. Run them from the
repository root, or from `backend/` those that follow the script's `cd backend`,
after the variables that they use.
[`test-unit.sh`](../../scripts/test-unit.sh) holds the commands of Vitest and pytest.

[Our mypy settings](../../backend/pyproject.toml) reject explicit `Any` (`disallow_any_explicit`)
and bare ignores (`ignore-without-code`). Strict mypy can still infer `Any` from
`response.json()`. Treat JSON as `object` and validate it before use.
Review [unresolved imports, aliases and typing exemptions](../../AGENTS.md#backend) manually.

## Converter

`backend/converter/` turns a Word document into a PDF with LibreOffice, inside a
container without a network. `backend/api/app/processing/pdf/` is the app's side. Developing
the app and `./scripts/test-unit.sh` need neither LibreOffice nor a container:
their tests play the converter with
[a stand-in](../../backend/api/tests/helpers/server/converter_stand_in.py). Without
[converters](../deployment/containers.md#without-converters), a filled
request with `"format": "pdf"` gets 503 `converter_unavailable`.

**Never run the service outside a container,** also not to see it fail. It ends
every process it can reach, which on your computer is your whole session. It
refuses unless it is process 1, and no test imports it.

```sh
./scripts/test-converter.sh
CONVERTER_RUNTIME=podman ./scripts/test-converter.sh
```

- The first build downloads LibreOffice and fonts.
- The tests run the service in one container and play the app in a second one.
- In the `test` image, [a stand-in](../../backend/converter/tests/inside/stand_in.py) takes
  LibreOffice's place and does what each document asks, also harmful things.
- Cambria is drawn with Caladea. Debian
  [describes it](https://packages.debian.org/trixie/fonts-crosextra-caladea) as
  having the same widths. Gotenberg
  [notes](https://github.com/gotenberg/gotenberg/blob/main/build/Dockerfile)
  that Debian's version is a later redesign that breaks lines elsewhere. Neither
  is checked against Cambria here.
- To install the newest LibreOffice, set `PACKAGES_UPDATED` in the
  [converter's Dockerfile](../../docker/converter.Dockerfile) to today. Do this monthly and after a
  Debian advisory. On `main`, a weekly job fails when the date is over 35 days
  old.

## Docker files

Everything for Docker is in [`docker/`](../../docker). Both images are built from
the main folder, and each takes only what its `.Dockerfile.dockerignore` file
names. Keep no `.dockerignore` in the main folder: `podman compose` would use it
instead.

`podman compose` copies the whole main folder before each build, installed
packages too. In a folder that has them, use `docker compose` with
[Podman's socket](#container-checks), which sends only what is needed.

## API contract

Before implementing API changes, follow the [spec-first workflow](http-api.md)
to review the contract and [generate the client and models](http-api.md#generate-the-client-and-models).
