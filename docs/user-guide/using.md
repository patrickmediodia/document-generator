# Using the app

[Start the app and make a template](../../README.md#start-the-app).
Keep it private to this computer with sign-in off.

## Add fields in Word

You can combine [names in double braces](../../README.md#make-a-template)
with content controls from Word's Developer tab.

| In Word | In the form |
| --- | --- |
| Plain or rich text | Text box |
| Date picker | Date |
| Drop-down list | List of choices |
| Combo box | List of choices, or type your own |
| Check box | Check box |

## Sign in on a shared computer

You can use any authorized device and open several tabs for the same account.
On a shared computer, **use a separate browser profile for each person**.
Never share a profile, even in a private window. We recommend separate
operating system accounts too. Anyone at an unlocked desktop can open
another profile or find files in a shared downloads folder.

A file requested before an account change can finish downloading afterward.
Protect your downloads folder and lock your computer when you leave.

Signing out does not stop a download that your browser has already started,
and it does not delete saved files.

If the app asks you to sign in, select **Sign in**. Finish in the new tab,
then return to the first one. If the page still asks you to sign in, select
**Check again**.

When the app detects that you’ve been signed out, it clears unsaved
answers. Sign in again to start at home, even with the same account. If
sign-in fails, try **Sign in** again. The app won’t repeat a download.
Check your browser’s downloads before you download another copy.

Reloading the page, switching accounts or changing the server’s account
key also discards unsaved answers. If the account changes while a form with
answers is open, the form says that they were cleared.

With sign-in on, switching windows cancels no upload or download, but the app
sends nothing more for your account until you return and it has checked who is
signed in. The earlier screen can stay for up to 10 seconds after you return, while the app
checks. A document that becomes ready while you are away may need **Try again**.
Dropping a file on the window counts as returning.

If that check fails, select **Check again**. Your answers stay until you
reload or close the tab, and the browser asks before you do either.

If the account changes silently while you stay in a tab or a window, answers
already on screen can stay visible until the app detects the change. There’s
no time limit on how long that can take. A sign-in from another tab of the
same browser profile is noticed at once: a window that you left then checks
again. If the account is different, it clears its answers and opens for that
account.

On a shared computer, follow these steps before you leave.

1. Save the documents that you need, and wait for them to finish
   downloading.
2. Select **Sign out** and confirm. This clears unsaved answers in every
   open tab in this profile. If the app says **You may still be signed in**,
   select **Try again** in the tab where you started. In other tabs, select
   **Check again** to see whether you’re still signed in. If another account
   has signed in meanwhile, **Try again** opens that account instead.
3. Sign out of your work account too, because signing out of the app leaves
   you signed in there. Open your organization's sign-in page (authentik) and
   sign out. If you signed in with Microsoft, sign out of Microsoft too, for
   example from your account menu on microsoft365.com. Closing the browser
   alone can leave you signed in.
4. Move or delete your downloaded files.
5. Close the browser.

## Your templates

The page shows each template as a card with its name, how many fields the app
found and when someone uploaded it. When sign-in is on, the gallery and
recycle bin also show who uploaded it. Uploading the same file again keeps
the original uploader. To see the same templates in rows, select **View**,
then **Table**. To switch back, select **View**, then **Gallery**.

- **Find** one by typing part of its name in the search box.
- **Add** one with **Upload**, or by dropping a `.docx` or `.dotx` file anywhere
  on the page. Upload one file at a time. If the app left anything in the
  document as it was, it lists it once, after the upload.
- **Delete** one with the button on its card or row. It goes to the recycle
  bin, and the message has "Undo".
- To open the bin, select **More**, then **Recycle bin**. Anyone can restore
  a template for 30 days. To remove it sooner, select **Delete for good**.

With sign-in on, only the uploader or an administrator can delete a template
or delete it for good. If the uploader is unknown, ask an administrator.
With sign-in off, anyone who can reach the app can do both.

Use the thumbnail to tell similar templates apart. It shows page one of the
template [as you uploaded it](#preview-a-template). So a private value left in
the file shows on its card, also to someone who is looking at your screen. The
app reads nearby thumbnails automatically, even before you open a card.

With sign-in on, everyone signed in sees the thumbnail and preview of every
template in the gallery, whoever uploaded it, with any value left in the file.

- A shaded block means the picture is in preparation or loading. While the
  server is busy, the app tries up to three more times by itself. If the block
  stays, scroll away and back or revisit the gallery to check again.
  If the picture still hasn’t appeared, reload the page later.
- A document icon means the picture failed or is unavailable. The app also
  leaves out the picture, but keeps the preview, for a page size that is
  unusual (under 2 or over 22 inches on a side), or that the app cannot be sure
  of. You can still [open the preview](#preview-a-template) or use the form.

For other errors, the page says why and what to do next. It follows your
system's light or dark setting, and everything works by keyboard.

## Compare files

To see the [fingerprint](templates.md#fingerprints) of the original upload,
hover over the circled **i** at the top right of a card or preview, or Tab to
it. The upload date stays on the card. In Table view, select the first eight
characters to open the full fingerprint.

1. Click or tap the **i**, or press Enter or Space, to keep the panel open.
2. Choose **Copy fingerprint**. If copying fails, select all 64 characters
   and copy them yourself.
3. Choose **Hide fingerprint** or press Escape to hide the panel. In the
   preview, press Escape again to return to the gallery.

## Preview a template

Select a card to see the whole document as you uploaded it, with its empty
fields as boxes. The app uses a
[converter](pdf.md) to prepare a PDF of it after upload. Opening a card reads
that PDF without sending answers or saving a file.

The preview and the thumbnail show what the file holds, and never your answers
in the form:

- Each field without a value, as a shaded box with its name. For a `{{name}}`,
  that is the name as typed. For a content control, it is the title, in place of
  Word's prompt. Without a title, it is the label that the form shows. A control
  that holds only `{{name}}` is without a value too.
- The text, date, choice or tick that a content control holds.
- Other text as typed, including `{{name}}` text that the form does not fill,
  and the rare field that a box could not replace without changing other text,
  such as one with hidden braces.
- With more than 5,000 empty places, no boxes. Fields show as typed.
- The result of each Word field as saved in the file, which can be old.
- The number of each page and the total number of pages, as in "Page 2 of 3"
  (`PAGE` and `NUMPAGES` fields). These are worked out. Other numbers about
  pages show what the file holds, such as the pages in a section, a
  cross-reference to a page, the page numbers in a table of contents or a sum
  such as "page number minus 1".
- Nothing for a `DATE` or `TIME` field without a saved result.
- No comments.
- Text deleted with tracking on, crossed out, even if it was hidden, unless the
  file was saved with the marks hidden. So deleted text can show on a card.
- A new result for some fields, not the saved one. One tracked deletion or
  move, or damaged field marks, leaves every field in the same part of the
  document, such as the body or a header, to be worked out again. A field there
  can show the day the preview or thumbnail was made, or "Error: Reference
  source not found".

Lines and page breaks can differ from Word and from the document that you
download, also because a box is not as wide as your answer.

- To read later pages, scroll inside the preview. With a keyboard, Tab to the
  document and use Page Down or Page Up.
- To enlarge the text, choose **Zoom in**. Use **Fit to width** to see the
  full width again. In the toolbar, use the left and right arrows to move
  between buttons.
- To return to the gallery, choose **Close**, press Escape or click outside
  the preview.

If the preview fails, the copy may still be in preparation, or, with sign-in
on, too many previews may be loading at once. Choose **Try again** when you
want to retry. You can still check the fingerprint and open
the form. If the app can no longer verify the copy, the preview closes. Select
the card again to reopen it.

Switching to another window or tab hides nothing. The thumbnails and an open
preview stay on screen, also for someone else who can see it.

## Fill in a template

Choose **Use this template** to open the form beside the templates. You can
do this while the preview loads. To skip the preview, open the card link in
a new tab or select the template name in the table. You can bookmark the form.

Each field appears once, in the order of the document, and one used in several
places says how often.

A field starts with what the template already holds: the text, date or choice
in its content control, and a tick. Word's prompt is not a value, and a
`{{name}}` field starts empty. Downloading a field with a value unchanged keeps
it as it is in the template, formatting included. Change it, or empty it, and
the document gets your answer. **Clear answers** brings the template's values
back. A field also starts empty if its places differ or the app cannot show what
it holds, and the upload message then names it. A box that is ticked in only
some places starts unticked and says so in the form.

- **Download** with **Download Word file** or **Download PDF**. If fields are
  blank, the app lists them first, and you can download anyway or keep editing.
  A PDF needs the app to [run in a container](../deployment/containers.md), and its
  lines and pages [can differ from Word](pdf.md).
- **Start again** with **Clear answers**, which asks first.
- **Close** the form with **Close**, Escape, a click beside it or your browser's
  Back button. If the form holds changes that you have not
  downloaded, the app asks whether to discard them or to keep editing. Discarded
  answers are gone, and the form opens fresh the next time.

When you’re signed in, **Check your browser’s downloads for your
document** means the browser asked for the file. The browser can still
block the download or you can cancel it. Check your browser’s downloads
before closing the form or selecting **Try again**. The app still warns you
before discarding answers because it cannot tell whether you saved the
file.

With sign-in on, the app
[limits downloads in progress](../deployment/containers.md#set-the-download-and-preview-limits)
for each person and for everyone together, and previews likewise. If it says
there are too many, wait for one to finish, then try again.

Answers are only kept while the form is open. Reloading or closing the tab loses
them, so the browser asks first in the same cases. Some phone browsers do not
ask.

## Files that the app accepts

Check the [upload limits](templates.md#accepted-files-and-limits) and
[content rules](templates.md#content-rules) before you upload. The app
refuses files with macros, passwords, embedded objects or linked pictures.
