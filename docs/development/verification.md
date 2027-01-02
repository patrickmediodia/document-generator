# Verification

Example tests cover the cases someone thought of. Two stronger checks cover the
parts where a mistake costs most.

- **Property tests** state a rule once and try it on many random inputs.
- **One Lean proof** covers a model of the field code rule, and random
  comparison connects that model to the app. [Lean](https://lean-lang.org/) is a
  language whose compiler checks proofs.

**The proof covers the model, not the Python.** The comparison is strong
evidence that the app is at least as strict as the model. It is not proof.

## Proved

In words: the model accepts a document exactly when every version of it, read
alone, is safe. A version is what is left after each tracked change is accepted
or rejected, so this holds for more versions than any test could try.

A version is safe when every field in it:

- ends, and has at most 19 others open around it
- has a listed code or none, with no ordinary text in the code
- gets no part of its code from a field inside it
- links only to `http`, `https`, `mailto`, `tel` or a place in the document
- parts a link's arguments, outside quotes, only with ordinary spaces, tabs and
  line breaks

Nor does the document have a separator or end with no field open, or
instruction text outside a field's instruction.

The statement is `accepted_iff_every_version_safe` in
[`Proof.lean`](../../tests/proofs/FieldCodes/Proof.lean). The build fails if the proof is
unfinished or uses more than Lean's three standard axioms.

To judge what it is worth, read what a safe version is, and ask whether it
describes Word fairly:

| File in `tests/proofs/FieldCodes/` | Says |
| --- | --- |
| `Content.lean` | What a document is, and its versions |
| `Reader.lean` | How one version is read: fields, nesting and at most 20 open |
| `Instruction.lean` | How a code and its arguments are read |
| `Address.lean` | Which link addresses are allowed |
| `Codes.lean` | Which codes and schemes are listed |
| `Examples.lean` | What the check says about small documents |

## Tested

| Test in `backend/api/tests/` | Rule |
| --- | --- |
| `test_field_model.py` | The app accepts no random document that the model refuses |
| `test_field_properties.py` | The app's field rules on random structures, including that ordinary edited fields are accepted |
| `test_queue_properties.py` | Each work queue keeps its limits and order, and gives everything back |
| `test_field_scan_properties.py` | Finding fields never crashes, repeats exactly and points at each marker |
| `test_damaged_database_properties.py` | One changed bit, or one older page, in any table or index of the database costs no template in the gallery its Word file. In the recycle bin, a changed bit can shorten a template's 30 days, which no check notices |
| `test_damaged_uploads.py` | A damaged document is accepted or refused with a code, and the filled copy of an accepted one can be uploaded again, with the [exceptions](#damaged-files) |

## Assumed, and not modeled

- **Word reads fields as the model does.** Word itself was not run.
- **The model shares the app's design.** `Instruction.lean`, `Address.lean`,
  `Reader.lean` and `Check.lean` follow the app's `field_codes.py` and `readings.py` closely, with
  the same states and switch letters. A mistake in that design passes both the
  proof and the comparison.
- **Blanks.** The model and the app take any Unicode space, such as a
  non-breaking one, to part two words. Whether Word does is not known. Outside
  quotes in a link's arguments, both refuse every space but an ordinary one, a
  tab or a line break, in instruction text or ordinary text.
- **What parts two changes.** The model has no equations or content controls.
  The comparison writes them between two changes as ordinary text, or leaves
  out an equation that shows nothing, so it covers only things that keep changes
  apart. In the app, an equation is part of one change with its neighbors only
  if it shows a letter or an object. An equation of empty structures, such as
  parentheses, parts them. Hidden text counts as a letter. An element in a line
  of text that holds only settings, or marks such as bookmarks, parts them too:
  a run, link, smart tag, custom XML, text direction or tracked change. It does
  so also inside one tracked change. Paragraphs, tables, rows and cells are not
  such elements, as they record their own changes. Which of these Word shows as
  parting two changes is not known.
- **Each change is decided on its own.** The comparison test decides which
  elements are one change: neighbors of one kind, author and date.
- **Turning XML into the model's form is not proved.** The test does it while it
  writes each document, for runs, paragraphs, tracked changes, alternative
  content and `fldSimple` without content.
- **Only the app has these rules,** which refuse more: at most 64 ways of reading
  a place, only listed elements inside a code, field elements only where Word
  writes them, and `delInstrText` only in a removing change.
- **Not in the comparison:** text boxes and other separate stories, changes to
  table rows and cells, and dates or authors that are missing.

## Run the checks

The unit tests need no Lean. They skip the comparison and print why. To change
`tests/proofs/` or compare before pushing, install Lean with
[elan](https://github.com/leanprover/elan), then run this from the repository
root:

```sh
./scripts/check-proofs.sh         # the same documents on every run
./scripts/check-proofs.sh 20000   # many more, from a new seed
```

The `Tests / proofs` job in CI runs the first one, with the Lean version that
[`lean-toolchain`](../../tests/proofs/lean-toolchain) names. To change the version, also
change the checksum in [`install-lean.sh`](../../scripts/ci/install-lean.sh).

## Replay a failure

The same commit draws the same inputs, so running the test again repeats it.

- **Property tests** print the smallest failing input or list of events. Add an
  input with `@hypothesis.example`, or write the events as an example test.
- **The comparison** prints the document. To try it on every run, add it to
  `_KNOWN` in `test_field_model.py`. Do this for a failure from a new seed,
  because later runs do not draw it again.

## Damaged files

`test_damaged_uploads.py` damages small documents that are built in code. A number
decides the document and the damage. Every pull request tries numbers 0 to 4999,
and the [weekly workflow](../../.github/workflows/damaged-files.yml) tries 200,000
new ones. It does not test the memory and time limits, which have their own
tests.

A filled copy of an accepted document can be uploaded as a new template, with
four exceptions. In each, the finished document is right.

- It has no fields left, as when its only fields were `{{name}}` text.
- An answer itself holds `{{` or `}}`, which reads as a field or as part of one.
- A control around `{{name}}` text is a field once the text is gone. If another
  kind of field has its name, the copy is refused for the clash. The first
  upload normally refuses such a clash. It passes only when damaged markup in
  the control hides that the control can become a field.
- Braces that were left over, as in `{{ti{{who}}ck}}`, can join into a name once
  the marker between them is filled. The copy is refused if a field of another
  kind has that name.

[`test-damaged-files.sh`](../../scripts/test-damaged-files.sh) is what the weekly
workflow runs. To repeat a failure, run this in `backend/` with the number it
names:

```sh
DAMAGE_FIRST=3696 DAMAGE_FILES=1 uv run --locked pytest api/tests/word/test_damaged_uploads.py
```

## Find a pytest case

In `Tests / backend 1`, `Tests / backend 2` or
`./scripts/test-unit.sh backend`, a line such as
`pytest-case 7 call failed 0.087s` identifies the eighth collected case.
A failed phase reports its own elapsed time right away. The `complete`
line gives the outcome and total time through teardown.

1. Check out the same commit and match the dependencies, environment and
   test selection of the run. An index only applies to that collection.
2. In `backend/`, list the cases locally without running them. Keep the
   list private because names can include test data.

   ```sh
   uv run --locked python -m pytest --collect-only -q \
     api/tests ../scripts/pylint_plugins/tests ../scripts/ci/tests
   ```

   Each CI job runs one shard, so for its indexes list that shard alone. Put
   `PYTHONPATH=../scripts/ci` before the command, and add
   `-p unit_shard --shard=1/2 --shard-lists=../coverage/shard-lists`, with
   `2/2` for the second job.

3. Count test IDs from zero in the order printed. Ignore messages and the
   final count. If the count differs from the run, check the setup before
   using the index.
4. If the ID starts with a bare filename, add its directory
   (`../scripts/ci/tests/` or `../scripts/pylint_plugins/tests/`).
5. Run `uv run --locked python -m pytest 'TEST_ID'` in `backend/`, replacing
   `TEST_ID` with the full ID. For database cases, match the
   [Postgres setup](getting-started.md#tests-on-postgres).

## Which check to use

- **Example test:** one behavior that can be written down. Start here.
- **Property test:** a rule for every input, such as a limit, a round trip or
  "never crashes". In the browser code, use it once there is such a rule with
  many orders of events. The page has none now.
- **Proof:** a rule where a failure is severe and random inputs cannot reach most
  cases. Each model is a second description to keep in step, so add one rarely.

If the model blocks useful work, delete `tests/proofs/`, its job and the comparison.
Nothing in the app depends on them.
