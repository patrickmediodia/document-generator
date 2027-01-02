# Sign-in

**Keep sign-in off and the app private to this computer** until
[#280](https://github.com/patrickmediodia/document-studio/issues/280), which
closes stalled download connections, and
[#288](https://github.com/patrickmediodia/document-studio/issues/288), which
keeps one person's slow requests from blocking everyone's saves, are done and
deployment is approved. To try sign-in before then, [run a local trial](authentik.md#run-a-local-trial).
Deploy the matching page and API together. Older clients that expect the
file in a signed-in POST response cannot download it.

Stored preview PDFs and thumbnails show templates as uploaded, so they can
contain private text and pictures, including values left in a template's
fields. With sign-in off, only the app on this computer serves them. With
sign-in on, every signed-in member can read them for any active template.
Under `/api/templates/{template_id}`, the page sends `X-Preview: 1` for `GET /preview` and `X-Thumbnail: 1` for
`GET /thumbnail`. For either file, it repeats the GET with `X-Preview-Check`
set to the returned ETag. Only 204 allows display. Closing a preview or
hiding a card cannot recall copies already released.

With sign-in configured, the app checks the source, session and
`X-Document-Account` before both [filled downloads](../user-guide/templates.md#filling).
The same checks apply to previews and thumbnails, including ranges and
display checks, before file lookup. The app checks the session again before
the first byte, each range, each display check and each further piece. Sign-out,
back-channel logout and expiry stop a running transfer. A preview's ETag works
only in the session that received it. Losing contact with the provider never
enables local previews.

## Prepare a shared installation

1. Set up [authentik and Microsoft](authentik.md) or another OpenID Connect
   provider. Keep the issuer and each person's subject (`sub`) stable.
   A new issuer or a fresh user database makes everyone a new person.
   Only administrators will then be able to delete earlier templates.
2. Give the app one HTTPS address on the private network. Run one process,
   with one replica. Keep the container port on loopback.
3. Configure the proxy to preserve `Host`, `Origin`, `Sec-Fetch-Site`,
   `Sec-Fetch-Mode` and `Sec-Fetch-Dest` as sent by the browser.
   Disable caching and access logs for the API. Exclude callback and download
   URLs, request IDs, cookies, account tags, headers and bodies from diagnostics
   and traces.
   When running from source, add `--no-access-log` to uvicorn.
4. Check DNS, certificates and connectivity in both directions. The app
   must reach the issuer and its endpoints. The provider's worker must
   reach the app's logout URL. Test from inside each network.
5. [Save and check a library copy](../deployment/containers.md#save) before updating.
   Review old templates before enabling the uploader rules. Only an
   administrator will be able to delete one without an uploader.

After the uploader update, the library will keep each uploader's issuer,
ID and name until their last template is permanently deleted. Copies can
keep these details until the copies expire.

## Configure the app

Use the same settings for every start, including updates. The example
uses Docker Compose from the repository root.

1. Store the provider's client secret as one UTF-8 line outside the repository.
2. Generate a separate random key **once** in a new private directory.
   For example, in that directory run `(umask 077 && openssl rand -out account.key 32)`.
   Keep the 32 raw bytes. Hex or Base64 text will fail.
3. Allow only the app user (UID 10001 in the container) and trusted operators
   to read both files. Back them up securely apart from the library. Keep the
   key across restarts and restores. Replacing it changes everyone's account
   tag and discards pending form work on the matching page.
4. Add these settings to `docker/.env`. Replace the examples with your values.
   Give absolute paths on the host. [Compose](../../docker/authentication.yaml)
   mounts the files as secrets.

   ```dotenv
   DOCGEN_PUBLIC_ADDRESS=https://documents.example.com
   DOCGEN_SIGN_IN_ISSUER=https://login.example.com/application/o/studio/
   DOCGEN_SIGN_IN_CLIENT_ID=studio
   DOCGEN_SIGN_IN_SECRET_FILE=/srv/secrets/studio/client
   DOCGEN_ACCOUNT_KEY_FILE=/srv/secrets/studio/account.key
   DOCGEN_SIGN_IN_GROUP=members
   DOCGEN_SIGN_IN_ADMIN_GROUP=administrators
   ```

5. Validate the settings and start the matching page and API together.

   ```sh
   docker compose -f docker/compose.yaml -f docker/authentication.yaml config --quiet
   docker compose -f docker/compose.yaml -f docker/authentication.yaml up --build --detach --wait
   ```

6. Check `/api/session` in a fresh browser at the public address. Expect
   `sign_in` true and `person` null. Check that `/api/templates` returns 401.
   Complete the [access checks](authentik.md#check-access) and
   [download checks](#check-signed-in-downloads) before sharing.
   A healthy `/api/health` proves neither sign-in nor provider availability.

### Settings and provider requirements

- Use lowercase hosts. Give the app address without a path or final slash.
  Copy the issuer exactly from discovery, including any final slash.
  HTTP works only on loopback for tests.
- Use a confidential client with authorization code, PKCE S256, discovery,
  RS256 signing and signed back-channel logout. The ID token needs
  `auth_time` and a `groups` list with the exact group names.
- Leave `DOCGEN_SIGN_IN_ADMIN_GROUP` unset to give nobody administrator
  rights. Administrators also need the required group.
- Leave `DOCGEN_SIGN_IN_SCOPES` unset for `openid profile` with authentik.
  Dex needs `openid profile groups`.
- Setting even one variable in the server environment triggers validation.
  Omit unused variables entirely. For startup errors check the named setting
  and file permissions. A wrong secret or group can pass startup and fail
  at login. For [backup](../deployment/containers.md#save) use the base file alone, even
  if the sign-in settings are broken.

## Check signed-in downloads

1. Allow concurrent requests through the proxy. Disable response buffering,
   caching, compression, retries and redirects for generation and downloads.
   Preserve the app's security headers. The page permits a frame only under
   `/api/downloads/` at the configured HTTPS address. The same rule uses the
   configured loopback origin for local HTTP tests.
2. Sign in through the proxy with a test account. Fill a sample template
   with invented answers. Request Word and PDF separately.
3. Check that the browser starts each file request while its generation
   POST is still open. Confirm the file contents. Never save network traces.
   If status lines arrive together after 15 seconds or the frame is blocked,
   keep access off and check buffering, security headers and proxy limits.

Each generation request holds a download place until the transfer ends. By
default one person has 5 places, across all their sessions, and the
installation 20. A request above either limit returns 503. See
[the limits and their memory use](../deployment/containers.md#set-the-download-and-preview-limits).
A blocked send times out after 60 seconds, and sending one whole file after
5 minutes. Data already handed to the connection may still arrive. Sign-out
and expiry do not stop a download that the browser has claimed.

Stored previews, thumbnails and their display checks have their own places,
with the same two numbers, so that browsing never takes a place from saving.
Each ends within 60 seconds.

Before updating or reverting, block new requests, let active transfers
finish and keep shared access and sign-in off. Switch both components
together. This download change needs no library migration. To undo it,
first lower `DOCGEN_ACTIVE_FILLS` to 10 or less, `DOCGEN_WAITING_FILLS` to 50
or less and `DOCGEN_APP_MEMORY_GIB` to 10 or less, because the earlier build
does not start above these. Then restore the previous matching format 5 build
and keep sign-in off.

## End access

1. Remove the person from the app groups in authentik. For a departure,
   deactivate the account too. For a role change remove just the old role.
2. End **all** their sessions in authentik. Removing a group or resetting
   a password left existing app sessions open in trials.
3. For a departure, revoke Microsoft assignment and sessions too. Disabling
   a Microsoft account alone can leave both other sessions active.
4. Check delivery of back-channel logout. If in doubt, after blocking
   re-entry, restart the app with both files to end **everyone's** sessions.
   Check that a fresh login gets only the intended access.

Sessions live in memory for at most 12 hours from login at the provider,
even during use. There is no idle timeout. App sign-out leaves authentik
and Microsoft signed in.

Warn people before restarting the app. A restart ends all sessions.
When a tab detects that its session ended, it discards unsaved answers.
Signing in again opens the home page, even for the same account.

## Shared computers

Allow any authorized device and multiple tabs for the same account.
Require a separate browser profile for each person. Never share a profile,
even with private windows. Recommend separate operating system accounts
and ask people to lock their screens. Give everyone the
[shared computer instructions](../user-guide/using.md#sign-in-on-a-shared-computer),
which say what can stay on screen or on disk and what to do before leaving.

## If sign-in stops working

- For a refusal check group membership, bindings and the provider's events.
  A return from the provider clears the previous session even on refusal.
- While authentik is down, existing app sessions can continue. New logins
  can fail with `sign_in=unavailable`. Check server and worker health,
  clocks, discovery and connectivity. A stopped worker can delay logout.
  [Recover authentik](authentik.md#recover-authentik) first.
- For emergency local access, disconnect every proxy and tunnel first.
  Verify only trusted people can reach loopback. On the server itself run
  `docker compose -f docker/compose.yaml up --detach --wait`.
  Everyone who can reach the app now has full access. New uploads will
  have no uploader. Start with both files again and repeat the checks
  before reconnecting other users.
- To roll back, isolate the app and [go back](../deployment/containers.md#go-back)
  with the page and API together. If storage changed, save the current
  library and restore the pre-update copy first. That copy lacks later edits.
  Keep versions without sign-in private to the server.
