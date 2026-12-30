---
name: pr-media
description: Show that a change works with screenshots or video in its pull request. Use when planning, capturing, attaching or refreshing evidence for anything people can see, such as the interface or a generated document.
---

# Show the change working in the pull request

## Choose the evidence

- **Something people see changed.** Use screenshots.
- **The proof is in movement or sequence,** such as a transition, focus order or
  recovery after an error. Use a short video as well.
- **Nothing visible changed.** Paste the request and response, or the command
  and its output, as text. Do not screenshot text. Remove credentials, cookies,
  authorization headers and local paths first.

Media supports the required checks and does not replace them. For each visible
criterion, cover what it names: themes, widths, and failure and empty states. If
it names none, capture light and dark at 320 and 1280 px, plus each changed
failure state. Leave out images that prove nothing new.

## Capture

1. Commit first. Run the real app from a clean checkout of the commit under
   review, following "Run from source" and "Browser tests" in
   `docs/development/getting-started.md`. Check
   that the ports you capture serve this checkout and not another one. Do not use
   mockups.
2. Use synthetic data only. Cause failures for real where you can, for example by
   stopping the API.
3. Save media outside the repository, or in the ignored `tests/e2e/test-results/`,
   which browser test runs clear. Never commit it to any branch.
4. Capture only the page, not the desktop or browser window. For a still, run this
   from `tests/e2e/`:

   ```sh
   npx playwright screenshot --viewport-size=320,568 --color-scheme=dark \
     --full-page --wait-for-selector="text=API connected." \
     http://localhost:5173 <output>/status-dark-320.png
   ```

   Wait for text that appears only in the state you are proving, so that the still
   does not show a loading state.

5. For video, use a throwaway Playwright script with
   [`recordVideo`](https://playwright.dev/docs/videos). Set its `size` to the
   viewport and close the context to save the file. Attach the WebM as it is.
   Keep it to one behavior and under 30 seconds. Save it as a `.cjs` file and run
   it with `NODE_PATH` set to the full path of `tests/e2e/node_modules`, so that it
   finds Playwright.
6. Open every file and watch every video. Check that it shows what you claim.

The repository is public, and only GitHub Support can delete an upload. Recapture
anything that shows a real person's data, a credential, a local path, a host name
or an account name.

A worker stops here. Hand over the files, the full commit SHA and, for each file,
its criterion, state, theme and width.

## Attach

Only the orchestrator, or a publisher it dispatches, attaches media, as part of
updating the pull request under `.workflow-kit/workflow/publication.md`. They
open every file first.

This needs GitHub CLI 2.99.0 or later, write access, and an OAuth or personal
access token. GitHub App tokens, including the one in GitHub Actions, cannot
upload. Images can be 10 MB, and so can videos on a free plan.

1. Save the live pull request body as `body.md` beside the media.
2. Under "Verification", give the captured commit SHA. Then add each file by its
   bare file name, with a caption that starts with the criterion ID:

   ```markdown
   **AC-003** Dark theme at 320 px with the API stopped.

   ![Status page in the dark theme saying the API is unavailable](status-dark-320.png)

   **AC-007** The API restarts, and reloading the page clears the error.

   ![](recovery.webm)
   ```

   Alt text says what the image shows. Video has none, so its caption must say
   what happens. A video reference must be alone in its paragraph to play inline.
3. From the folder that holds the media, attach every file in one command. It
   replaces the names with uploaded links.

   ```sh
   gh pr edit <number> --repo patrickmediodia/document-studio \
     --body-file body.md \
     --attach status-dark-320.png --attach recovery.webm
   ```

4. If the command fails, some files may have uploaded. Save the live body as
   `body.md` again before retrying, and attach only the files it still names
   locally.

If `gh` cannot attach, ask the user to update it or to drag the files into the
pull request in a browser. Keep the evidence pending until then. Do not use
another host, a media branch or an unofficial upload tool.

## Check the result

- Every link loads. Use a GET request without signing in, because HEAD requests
  fail: `curl -sL -o /dev/null -w '%{http_code} %{content_type}\n' <url>` should
  print `200` and an image or video type.
- No local file name is left in the body that
  `gh pr view <number> --repo patrickmediodia/document-studio --json body`
  returns.
- Everything renders. Fetch the rendered body with
  `gh api repos/patrickmediodia/document-studio/pulls/<number> -H 'Accept: application/vnd.github.html+json' --jq .body_html`
  and count one `<img` or `<video` for each file. A video player shows its file
  name, which is expected. Do not post this output, because it contains signed
  links.

## When the revision changes

Compare the new commit with the captured one. Recapture anything the difference
could affect, and replace the old media and SHA. Otherwise keep the captured SHA,
and record the new one and why the media still applies.

This skill grants no permission to publish, approve or merge.
