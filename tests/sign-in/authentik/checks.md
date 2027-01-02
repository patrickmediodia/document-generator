# Check the branded trial in Chromium

Use [fresh trial data](../../../docs/security/authentik.md#try-the-branded-flow).
Keep credentials, invitations, redirects and session responses private.
Turn off traces, recording and network logs. Use a new browser context for
each case. In DevTools, enable a virtual CTAP2 authenticator with user
verification. Keep its credentials in memory only.

## Choose a method

1. Open <http://localhost:18562/api/session/login>. Check the app name,
   **Sign in**, a labeled username field and **Continue with Microsoft**.
2. Tab through the form. Check focus, accessible names and activation with
   the keyboard.
3. Choose Microsoft. Check that only the loopback stand-in receives the
   authorization request. Check that the native alert shows “Sign-in
   cancelled. Try again.” Retry and check that the app's
   `/api/session` still reports a null person.
4. Try an unknown username, then a known username with an incorrect
   password. Expect the same error at the same step. Check the announcement
   with a screen reader and retry without refreshing.

## Check access

1. Open [enrollment](http://localhost:18559/if/flow/studio-enroll/)
   directly, then try expired, reusable and unbound invitations. Expect
   refusal before any account form.
2. Use a fresh invitation. Set up a synthetic account. Try the same link in
   another context. Check that only one account exists and it has no groups.
   Verify that the app refuses access.
3. With a fresh member, cancel WebAuthn setup. Check that neither service
   has signed you in. Complete setup, then end the provider session. Try
   again without the key, then with it. Repeat for the administrator.
4. Use the three seeded accounts for the local [role and revocation checks](../../../docs/security/authentik.md#check-access).
   Skip Microsoft. Repeat sign-in and logout in the same context.
   Confirm that ending all provider sessions ends access across browsers.
5. Compare the [provider settings](../../../docs/security/authentik.md#provider-settings)
   with the original trial. Check the exact discovery issuer against the
   API setting. The callback carries no `iss`. In a disposable browser test,
   add the other issuer as `iss`. Expect sign-in failure and a null person.
6. Open the source [sign-in](http://localhost:18559/if/flow/studio-source-authentication/)
   and [enrollment](http://localhost:18559/if/flow/studio-source-enrollment/)
   flows directly. Neither may create a user or sign in.
   Check that account settings and sign-out still work. A recovery link
   signs in without a key, which the owner accepted for this trial only.

## Check the sign-in chooser

Run these only with the
[chooser](../../../docs/security/authentik.md#try-the-sign-in-chooser) on.
Skip the first section. Its link now leads to the app.

At <http://localhost:18562>, select **Sign in**. The new tab shows the card.
Select the local account action, and press Back. Select the Microsoft
action, then **Back to** the app on the refusal page. Expect the card, where
both actions work again. Then open <http://localhost:18562/sign-in> while
signed in. Expect the gallery.

The link leads to the gallery while the app is signed in, and to the card
otherwise. If only authentik is still signed in, the local account action
signs in without a password.

1. Open <http://localhost:18562/api/session/login?method=local>. Expect the
   Username field. Replace `local` with `microsoft`. Expect “Sign-in
   cancelled. Try again.” without seeing a Username field first. Repeat both,
   in both orders and in new browser contexts.
2. Sign in as `member` with the password and security key. Try once with
   user verification off, then again with it on. Sign out of the app and
   use each method again. The authentik session signs you in.
3. Open `/api/session/login` with `method=other`, then with two methods.
   Expect `/?sign_in=failed`. Open
   <http://localhost:18559/if/flow/studio-entry/?studio_entry=local>. Expect
   “Sign-in failed. Try again.”
4. Start local sign-in in one tab. In another, start Microsoft, then press
   Back and at once start local sign-in in the first tab again. It may say
   “Sign-in failed. Try again.” once. A second try must reach Username. No
   one may be signed in.
5. Restart authentik and the app. Repeat steps 1 and 2.

## Check readability

Repeat at 320, 390, 900, 901 and 1280 CSS pixels, in light and dark mode,
then at 200% zoom. Cover the username, password, security key, invitation,
error, refusal and sign-out pages. Check for clipping, contrast, visible focus
and keyboard order. Check that the whole cancellation message and its dismiss
button fit the screen. Dismiss it with the keyboard.

Compare each page with the approved sign-in card: the background, the card's
width, corners and shadow, the logo beside the app name, the fields and the
buttons. Above 900 pixels, the paper and pen appear beside the card. At 900
and below, they are hidden. In dark mode they have no rings. With a screen
reader, check that each page still has its heading.

Repeat with artwork blocked, with custom brand CSS removed in the trial
admin interface, then with both unavailable. Reload after each change.
Without the CSS, a long alert is cut off at 320 pixels. Expect it to go away
after about 8 seconds, with both choices still usable.
