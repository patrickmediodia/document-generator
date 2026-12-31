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

If the app asks you to sign in, select **Sign in**. Finish in the new tab,
then return to the first one. If the page still asks you to sign in, select
**Check again**.

When the app detects that your session ended, it clears unsaved answers.
Sign in again to start at home, even with the same account. If sign-in
fails, try **Sign in** again. The app won’t repeat a download. Check your
browser’s downloads before requesting another copy.

Reloading the page, switching accounts or changing the server’s account
key also discards unsaved answers.

If the account changes silently while you stay in a tab, answers already
on screen can stay visible until the app detects the change. There’s no
time limit on how long that can take.

On a shared computer, follow these steps before you leave.

1. Save any documents you need.
2. Select **Sign out** and confirm. This clears unsent answers in every open
   tab in this profile. If the app cannot confirm sign-out, select
   **Retry sign-out** in the tab where you started. In other tabs, select
   **Check again** to see whether you’re still signed in.
3. Sign out of your sign-in provider too. Signing out of the app
   leaves that session open.
4. Close the browser.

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

When something fails, the page says why and what to do next. It follows your
system's light or dark setting, and everything works by keyboard.

## Fill in a template

Select a template’s name to open its form beside the templates. Close it with
**Close**, Escape, a click beside it or your browser's Back button. It has its own
address, so you can bookmark it or open it in a new tab. Each field appears
once, in the order of the document, and one used in several places says how
often.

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
- **Close** when you are done. If the form holds changes that you have not
  downloaded, the app asks whether to discard them or to keep editing. Discarded
  answers are gone, and the form opens fresh the next time.

When you’re signed in, **Download requested** means the browser asked for
the file. The browser can still block the download or you can cancel it.
Check your browser’s downloads before closing the form or selecting **Try
again**. The app still warns you before discarding answers because it
cannot tell whether you saved the file.

Answers are only kept while the form is open. Reloading or closing the tab loses
them, so the browser asks first in the same cases. Some phone browsers do not
ask.

## Files that the app accepts

Check the [upload limits](templates.md#accepted-files-and-limits) and
[content rules](templates.md#content-rules) before you upload. The app
refuses files with macros, passwords, embedded objects or linked pictures.
