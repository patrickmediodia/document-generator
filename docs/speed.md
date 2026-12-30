# Speed

The app is meant for about 50 people, one Linux computer and a library of up to
50 GB. This says how fast it should be, how fast it was, and how to measure it
again.

## Targets

They follow known limits. An answer within [0.1 seconds feels instant, within 1
second keeps the flow of thought, and within 10 seconds keeps the
attention](https://www.nngroup.com/articles/response-times-3-important-limits/).
[Web Vitals](https://web.dev/articles/vitals) asks for 2.5 seconds to show a page
and 0.2 seconds to answer a key.

- **Busy minute:** 50 people click on, 7 seconds after each answer, the pause that
  [TPC-W](https://www.tpc.org/tpcw/TPC-W_wh.pdf) uses. Real use is far quieter,
  because filling in a form takes minutes.
- **Same second:** all 50 do one thing at once. This is rare, so some may be asked
  to try again.
- **Phone:** a processor slowed down 4 times, as
  [Lighthouse](https://github.com/GoogleChrome/lighthouse/blob/main/docs/throttling.md)
  does.

Four targets come from the app itself:

- **55 seconds for a PDF:** the app gives up then.
- **4 GB:** 80% of what the app's container may use.
- **2.5 times as long for twice the size:** in step with the size, with room for
  noise.
- **30 seconds for a start that clears up:** what `compose.yaml` gives a start.

## Results

Measured on 26 December 2026, when uploads and documents shared 16 places and 3
turns, on a laptop with a Ryzen 5 7535U (6 cores), 14 GB of
memory, Linux 6.19 and Podman 5.8, with 1,000 templates of 20 fields and 5 pages.
Other programs ran beside it. Where two numbers stand, they are the lowest and
highest of up to three runs. The slowest 5% of fewer than 20 answers is the slowest
one.

**Busy minute:** nobody was refused.

| | Middle | Target | Slowest 5% | Target | |
| --- | --- | --- | --- | --- | --- |
| List of templates | 0.03 to 0.04 s | 0.1 s | 0.06 to 0.11 s | 1 s | Met |
| A form's data | under 0.01 s | 0.1 s | 0.02 s | 1 s | Met |
| Upload | 0.3 to 0.5 s | 1 s | 0.4 to 0.7 s | 3 s | Met |
| Word download | 0.4 s | 1 s | 0.5 to 0.8 s | 3 s | Met |
| PDF | 0.8 to 0.9 s | 3 s | 1.0 to 1.4 s | 10 s | Met |

**Same second:** 16 of 50 uploads, Word downloads and PDFs were done, and 34 were
told at once to try again. That is the [limit](templates.md#checking-uploads-and-filling).

| | Slowest 5% | Target | |
| --- | --- | --- | --- |
| List of 1,000 templates | 3.5 to 6.3 s | 1 s | **Missed** |
| A form's data | 0.1 s | 1 s | Met |
| Upload, Word download | 1.2 to 3.5 s | 10 s | Met |
| PDF | 3.4 to 5.8 s | 55 s | Met |

**The page**, without the time of the server. Each number is the middle
of three rounds. Scrolling never paused for over 0.02 seconds, or 0.07 on a phone.

| | Opened | Target | Slowest key | Target | |
| --- | --- | --- | --- | --- | --- |
| Gallery, 10 or 100 templates | 0.1 to 0.3 s | 1 s | 0.05 s | 0.2 s | Met |
| Gallery, 1,000 templates | 0.6 to 1.0 s | 1 s | 0.22 to 0.32 s | 0.2 s | **Missed** |
| Form, 10, 100 or 500 fields | 0.4 to 0.8 s | 1 s | 0.03 s | 0.2 s | Met |
| Gallery on a phone, 10 or 100 | 0.4 to 0.7 s | 2.5 s | 0.13 s | 0.2 s | Met |
| Gallery on a phone, 1,000 | 2.7 to 2.8 s | 2.5 s | 0.9 to 1.0 s | 0.2 s | **Missed** |
| Form on a phone, 10 or 100 fields | 0.6 to 1.0 s | 2.5 s | 0.06 s | 0.2 s | Met |
| Form on a phone, 500 fields | 2.44 to 2.56 s | 2.5 s | 0.10 s | 0.2 s | **Missed**, just |

**Everything else**

| | Result | Target | |
| --- | --- | --- | --- |
| Most memory of the app | 3.0 GB with two of the heaviest uploads and four of the heaviest fillings at once (29 December 2026) | 4 GB | Met |
| Most memory of a converter | 84 MB, with short documents | 1 GB | Met |
| Check or fill 100 fields and 50 pages | 0.2 to 0.3 s | 1 s | Met |
| A document of twice the size | At most 2.4 times as long, and twice the memory | 2.5 times | Met |
| The list, while someone sends slow files | 0.08 s | 1 s | Met |
| The list, while someone sends 1 MB of wrong answers again and again | 7.5 to 9 s | 1 s | **Missed** |
| Start with 1,000 templates | 1.1 to 1.2 s | 10 s | Met |
| Start after a stop that left 3,000 files to delete | 30 to 170 s (calculated from 1,000 files: 11 to 56 s) | 30 s | **Missed** |

The page never sends wrong answers of that size, so that takes a program made to
harm the app. Files are left to delete only if the app stops while it removes many
templates at once.

Twelve kinds of documents that repeat one thing were doubled until a limit stopped
them. Text controls inside 230 nested changes take longest: 6 seconds for 100,000.
Most kinds are stopped by the limit of 20 MB of XML, with `contents_too_large`.
Many bookmarks deep inside a text box, which no ordinary document has, are
accepted but then meet the limit of 10 seconds when filled, with `check_failed`.

**Not measured:** a library with 50 GB of files, a real phone, PDFs of long documents,
and Docker.

## Measure again

Install the dependencies [to run from source](development.md#run-from-source), and
Chromium as for the [browser tests](development.md#browser-tests). The `page`
measurement needs Node.js 22.18 or later. Close other programs. The load in
`/proc/loadavg` should be under 2.

```sh
./tests/speed/measure.sh whole_app   # 50 people and starts, in containers, 5 minutes
(cd frontend && npm run build) && ./tests/speed/measure.sh page   # 3 minutes
./tests/speed/measure.sh growth      # documents of growing size, 6 minutes
```

`whole_app` needs Docker, or
[Podman's socket](development.md#container-checks). It uses a project of its own on
port 18600, and removes it at the end. `growth` also takes the names of the kinds
in [`word_files.py`](../tests/speed/word_files.py). All of the data is made up.

## Before adding automatic previews

Measure the original form on a quiet eight-core Linux computer. Use a local
container runtime with visible host processes, Node.js 22.18 or later,
Chromium as above, `ps` and Poppler's `pdftotext`. Record the commit, hardware,
CPU quota, load and tool versions. Keep these fixed for the comparison.

```sh
./tests/speed/measure.sh capacity
```

The command builds the app and four converters in the disposable Compose
project `docgen-preview-capacity` on port 18690. It checks for existing
data and containers first and removes the project at the end.

1. Open separate visible Chromium tabs for 20 editors with distinct five-page,
   20-field agreements. Repeat with one shared agreement. The fixture and
   schedule use no randomness.
2. Type one character every six seconds for five rounds. Stagger the editors
   evenly. In each tab, wait one second after input, then send the current
   answer to the PDF endpoint. Cancel on the next input.
3. From two other clients, upload a new agreement and download a PDF every six
   seconds until the last response. Check the upload ID, page count and text
   of the download. Keep answers and PDFs in memory only.
4. Repeat both mixes with 50 editors, adding a simultaneous edit at 36 seconds.

Times are in milliseconds. Read `opened` and the initial PDF separately.
`lag` measures the driver's delay in sending keys. `key` runs from input to
the second animation frame. `service` includes queueing and transfer for
successful requests. `elapsed` adds the wait after input. `within` counts
valid PDF responses within three seconds of input. A late, cancelled, failed
or missing response counts as a miss. There are no retries in this baseline.
The last response per editor includes failures. The process samples every
100 ms include startup. Summed Chromium RSS counts shared memory more than
once. A converter counts as active while it has a child process.

If fewer than 95 of either set of 100 responses arrive in time, stop.
On other hardware, use `capacity --diagnostic` to collect both mixes even
when late. Keep those results separate. Neither run measures rendering.
To verify previews, repeat through the viewer, time the frame after the
matching page paints and check recovery under pressure. Record real pauses
from consenting testers separately from the assumed six seconds.

## In CI

No check in CI has a limit in seconds, because they differ from run to run.

- [`test_word_growth.py`](../backend/api/tests/word/test_word_growth.py) counts the lines
  of code that checking and filling run for each field, paragraph and so on. It
  fails when that number doubles, or grows with the document. A second test
  compares how long two sizes take, also of one paragraph with many names, and
  fails if four times the size takes over 8 times as long. Neither notices a
  library call that becomes slower by the same factor for every size.
