# Set up authentik and Microsoft sign-in

Start with the [local trial](#run-a-local-trial). Keep the shared installation
offline until the [app is ready](authentication.md). The app talks only to authentik.
Microsoft Entra ID signs people in to authentik. Each connection has its own
client ID, secret and return address.

## Configure authentik

1. Follow the [Docker Compose installation](https://docs.goauthentik.io/install-config/install/docker-compose/).
   Use a supported, patched version. The trial uses 2026.11.1. Budget at least
   two processors and 2 GB of memory for authentik. Keep PostgreSQL private.
2. Before starting, remove the Docker socket mount and the worker's
   `user: root` override. Use the image user and give it access to its data.
   Set `AUTHENTIK_WEB__BASE_URL` for server and worker to the public HTTPS
   origin, for example `https://login.example.com`.
3. Complete initial setup privately. Require phishing-resistant MFA such as
   WebAuthn for administrators and users, including on any fallback path.
   Keep local enrollment invitation-only. Test recovery before enforcing MFA.
4. In **Directory → Groups**, create `members` and `administrators` as ordinary
   groups. Add only approved users. App administrators need both groups.
5. Under **Applications**, create an application with slug `studio` and an
   OAuth2/OpenID provider. Use the [provider settings](#provider-settings).
6. Bind **members** to the application under **Policy / Group / User Bindings**.
   An application with no binding lets everyone in. Check there is no other
   route to a grant.
7. Copy the provider's issuer, client ID and secret into the
   [app settings](authentication.md#configure-the-app).

### Provider settings

Replace the example app address. A blank redirect field can accept the first
address used. Enter the exact URL before granting access.

| Field | Value |
| --- | --- |
| Client | Confidential, ID `studio`, generated secret |
| Grant types | Authorization code (`authorization_code` must also be set when using the API) |
| Authorization and invalidation | Default provider implicit consent and default provider invalidation flows |
| Redirect | Strict, `https://documents.example.com/api/session/callback` |
| Logout | Back-channel, `https://documents.example.com/api/session/backchannel-logout` |
| Subject | User UUID. Never change this or the issuer |
| Signing key | RSA signing certificate for RS256 |
| Scope mappings | Default `openid` and `profile`, include claims in the ID token |

## Connect Microsoft 365

Ask a tenant administrator to run these steps with test identities before
admitting anyone. These [Entra source settings](https://docs.goauthentik.io/users-sources/sources/social-logins/entra-id/oauth/)
use the worldwide cloud.

1. In Entra **App registrations**, register authentik for this organization
   only. Use **Web** and `https://login.example.com/source/oauth/callback/entra-id/`
   with your authentik host. Keep the final slash.
2. Record the application and directory IDs. Under **Certificates & secrets**,
   create a client secret and store its **Value** privately. Schedule rotation
   before expiry. Update authentik and test before retiring the old secret.
3. Grant admin consent for delegated Microsoft Graph permissions `openid`,
   `profile`, `email` and `User.Read`. Manage app groups locally in authentik.
4. In **Enterprise applications**, open the app's properties and set
   [Assignment required](https://learn.microsoft.com/en-us/entra/identity-platform/howto-restrict-your-app-to-a-set-of-users)
   to **Yes**. Assign only approved test people under **Users and groups**.
   Single tenant includes guests. Global Administrators can bypass assignment.
5. In authentik **Directory → Federation and Social login**, add an
   **Entra ID OAuth Source** with slug `entra-id`. Enter the application ID
   as consumer key and the secret value as consumer secret.
6. Set all four URLs below. Replace `TENANT` with the directory ID.
7. Check the source authentication and enrollment flows. Put restrictions
   in those flows. A policy on the source alone does not enforce them.
   Match accounts by unique identifier. Avoid automatic linking by email.
   Add the source to the login flow's identification stage.
8. Sign in with each approved test identity to create its authentik account.
   Verify the identity before granting groups. Repeat the access checks.

| Field | URL |
| --- | --- |
| Authorization | `https://login.microsoftonline.com/TENANT/oauth2/v2.0/authorize` |
| Access token | `https://login.microsoftonline.com/TENANT/oauth2/v2.0/token` |
| Profile | `https://graph.microsoft.com/v1.0/me` |
| OIDC JWKS | `https://login.microsoftonline.com/TENANT/discovery/v2.0/keys` |

## Check access

Use separate private browser sessions. Open `/api/session/login` at the app,
then inspect `/api/session` privately. Never share responses or redirect URLs.

- A member has `is_administrator` false. Someone in both groups has true.
  Someone in only the administrators' group must be denied.
- With Microsoft, try an assigned member, an assigned guest without the app
  group and an unassigned non-administrator. Only the first should get in.
  Disable the test member in Microsoft and verify a fresh Microsoft login
  fails. Check existing sessions separately.
- [End access](authentication.md#end-access) for a test member. Verify `person`
  becomes null in every browser and the next login fails. If it stays live,
  check the worker and the route to the back-channel URL.

## Update and back up authentik

The owner should monitor [security advisories](https://github.com/goauthentik/authentik/security/advisories)
and apply fixes promptly. Follow the [upgrade sequence](https://docs.goauthentik.io/install-config/upgrade/).
Never skip a major release. Downgrades are unsupported.

1. Stop the worker and server, leaving PostgreSQL running.
2. Save a database dump on encrypted storage. Adapt the service and database
   names to your Compose file. The trial uses
   `docker compose exec -T db pg_dump -U authentik -Fc authentik >trial.dump`.
3. Save `/data`, any custom mounts, Compose files and settings including
   `AUTHENTIK_SECRET_KEY`. Protect these copies like credentials. Limit access
   and retention. They include personal data and events, which authentik
   [keeps for 365 days by default](https://docs.goauthentik.io/sys-mgmt/settings/).
4. Rehearse recovery on an isolated copy. Apply the release instructions
   and check both services and sign-in after each upgrade.

## Recover authentik

- If the administrator is locked out, run
  `docker compose exec server ak create_recovery_key 10 akadmin`
  in a private terminal. Use the link within ten minutes. Protect it like a
  password.
- For a failed upgrade, start an isolated installation at the saved versions
  with the saved settings and files. Keep the server and worker stopped.
  Restore the dump into an empty database, for example
  `docker compose exec -T db pg_restore -U authentik -e -d restored <trial.dump`.
  Point both services at the restored database before starting them.
  Review restored accounts and sessions for revoked access, then repeat the
  [access checks](#check-access) before reconnecting.

## Run a local trial

Use Docker Compose on a disposable Linux host with ports 18559–18562 and 18564 free.
The [trial](../../tests/sign-in/authentik/compose.yaml) uses host networking
for its worker and bootstrap credentials. Never use it for real accounts.
For Microsoft cancellation, invitations and WebAuthn, run the
[branded trial](#try-the-branded-flow) separately.

1. From the repository root, after [installing dependencies](../development/getting-started.md#run-from-source),
   open a fresh shell with no app or Compose overrides. Set up a private
   temporary directory. Stop on errors and keep command tracing off.

   ```sh
   umask 077
   trial=$(mktemp -d) || exit 1
   export COMPOSE_FILE="$PWD/tests/sign-in/authentik/compose.yaml"
   export COMPOSE_ENV_FILES="$trial/vars"
   for name in DB_PASSWORD KEY ADMIN_PASSWORD CLIENT_SECRET PASSWORD
   do
     value=$(openssl rand -hex 32) || exit 1
     printf 'TRIAL_%s=%s\n' "$name" "$value"
   done >"$trial/vars"
   docker compose up -d
   ```

2. Wait until `docker compose ps` shows all three services healthy.
   Migrations can take longer than the first health checks.
   Wait for the default flows and scope mappings to appear in the admin
   interface at <http://127.0.0.1:18559> (user `akadmin`, password
   `TRIAL_ADMIN_PASSWORD` from the private file). Apply the
   [blueprint](../../tests/sign-in/authentik/trial.yaml) once. Check for
   validation errors even on exit zero.

   ```sh
   docker compose cp tests/sign-in/authentik/trial.yaml worker:/blueprints/trial.yaml
   docker compose exec -T worker ak apply_blueprint /blueprints/trial.yaml
   ```

3. Build the page and start the API with it in that shell.

   ```sh
   (cd frontend && npm run build)
   . "$trial/vars"
   printf '%s' "$TRIAL_CLIENT_SECRET" >"$trial/client"
   openssl rand -out "$trial/key" 32
   export DOCGEN_SIGN_IN_SECRET_FILE="$trial/client" DOCGEN_ACCOUNT_KEY_FILE="$trial/key"
   export DOCGEN_DATA_DIR="$trial/library" DOCGEN_FRONTEND_DIR="$PWD/frontend/dist"
   export DOCGEN_PUBLIC_ADDRESS=http://localhost:18562
   export DOCGEN_SIGN_IN_ISSUER=http://127.0.0.1:18559/application/o/studio/
   export DOCGEN_SIGN_IN_CLIENT_ID=studio DOCGEN_SIGN_IN_GROUP=members
   export DOCGEN_SIGN_IN_ADMIN_GROUP=administrators
   (cd backend/api && uv run --locked uvicorn app.main:app --no-access-log --host 127.0.0.1 --port 18562)
   ```

4. At <http://localhost:18562> run the [access checks](#check-access)
   without Microsoft. Use `member`, `admin` and `outsider` respectively,
   all with `TRIAL_PASSWORD`.
5. Stop the API with Ctrl+C. Verify `docker compose ps` shows only
   `studio-authentik-trial` services. Run `docker compose down -v`, delete
   the temporary trial directory and close the shell.

## Try the branded flow

Use a separate, disposable Linux installation. Stop and remove the original
trial first. Keep ports 18559–18564 free. Never attach existing data,
credentials or browser profiles. Only use local services.

The branded trial uses `localhost` for WebAuthn. Its issuer differs from the
original, and cookies can reach both local ports. Use the original trial
for the cross-site callback check. The branded trial changes sign-in for
the whole instance. Its Microsoft stand-in always refuses access.

1. Start the [stand-in](../../tests/sign-in/authentik/refusal.py) in its own
   terminal at the repository root. Keep it running until cleanup.

   ```sh
   uv run --project backend/api --locked uvicorn refusal:app \
     --app-dir tests/sign-in/authentik --no-access-log --host 127.0.0.1 --port 18563
   ```

2. In a fresh shell, follow [local trial step 1](#run-a-local-trial)
   through creation of the private variables file. Replace the startup
   command with these commands.

   ```sh
   config=tests/sign-in/authentik
   export COMPOSE_FILE="$COMPOSE_FILE:$PWD/$config/branded.yaml"
   TRIAL_APP_NAME=$(node -p "require('./frontend/src/app-name.json').appName") || exit 1
   export TRIAL_APP_NAME
   docker compose up -d
   docker compose ps
   ```

3. Wait for all three services to be healthy, then run these commands. They
   wait for authentik's own blueprints first. One applied later replaces the
   trial's sign-in fields, even after the default flows appear. If the wait
   takes over 10 minutes, stop it and start again with fresh state. Stop on
   any validation failure, even if the exit status is zero.

   ```sh
   until docker compose exec -T worker ak shell -c '
   from authentik.blueprints.models import BlueprintInstance as B
   ready = B.objects.filter(name="Default - Authentication flow", status="successful")
   raise SystemExit(not ready.exists() or B.objects.filter(status="unknown").exists())
   ' >/dev/null 2>&1
   do sleep 5; done
   for file in trial choices invited branding
   do
     docker compose cp "$config/$file.yaml" "worker:/blueprints/$file.yaml" || exit 1
     docker compose exec -T worker ak apply_blueprint "/blueprints/$file.yaml" || exit 1
   done
   ```

4. Follow local trial step 3 with this issuer in place of the original.

   ```sh
   export DOCGEN_SIGN_IN_ISSUER=http://localhost:18559/application/o/studio/
   ```

5. Open <http://localhost:18559> with a virtual authenticator and the
   bootstrap administrator. Under **Directory → Invitations**, create a
   short-lived, single-use invitation bound to **Invited user enrollment**.
   Keep the link private. Opening it consumes it, even if setup stops.
6. Run the [browser checks](../../tests/sign-in/authentik/checks.md).
   Verify the discovery issuer at
   [the branded discovery endpoint](http://localhost:18559/application/o/studio/.well-known/openid-configuration).

### Try the sign-in chooser

The chooser lets the app say how a person wants to sign in. It is off by
default and set up only for this trial. The app adds its own
`studio_entry` value, `microsoft` or `local`, to the authorization request.
authentik has no such option. The
[chooser blueprint](../../tests/sign-in/authentik/chooser.yaml) gives the
Studio provider its own authentication flow, which reads the value and
opens the matching flow. It denies any other request. The value is a
preference and gives no access.

1. Follow the steps above. In step 3, also apply `chooser.yaml`, after the
   other blueprints.
2. Before starting the API, build the page, serve it in place of the test
   form and turn the chooser on, in the same shell. Only the built page has
   the sign-in card.

   ```sh
   (cd frontend && npm run build)
   export DOCGEN_FRONTEND_DIR="$PWD/frontend/dist"
   export DOCGEN_SIGN_IN_CHOOSER=authentik
   ```

3. After a Microsoft refusal, Back does not return to the card. Give
   authentik's pages a link to it. Sign in to
   [the system settings](http://localhost:18559/if/admin/#/admin/settings)
   as the administrator. Under **Footer links**, add `Back to` and the app's
   name, with the address `http://localhost:18562/sign-in`, then save. The
   link shows on every page of this authentik instance. No blueprint can set
   it.
4. Run the
   [chooser checks](../../tests/sign-in/authentik/checks.md#check-the-sign-in-chooser).

The blueprint relies on authentik's policies and on internal names in its
session. Run the checks again after every authentik upgrade.

To remove the chooser, take away the setting and the blueprint together.
With only the setting removed, authentik denies every new sign-in. Stop the
API, unset `DOCGEN_SIGN_IN_CHOOSER`, then
[remove the brand](#remove-the-brand) and start again with fresh state,
without `chooser.yaml`. Close every trial browser context. Check sign-in,
sign-out and that `/api/session/login` leads to authentik.

### Limits of the trial

- Both source flows refuse access. No Microsoft tenant, account linking or
  live provider error has been tested. The stand-in sends `access_denied`
  with “Sign-in cancelled. Try again.” Authentik can display a provider's error
  description verbatim. Never substitute real source settings.
- WebAuthn setup follows the local password. Enrollment creates an account
  without groups or a session. Approve membership separately.
- The [administrator recovery link](#recover-authentik) signs someone in
  directly, without WebAuthn. Keep that emergency procedure private. Do
  not use the trial as a deployment template.
  [#287](https://github.com/patrickmediodia/document-studio/issues/287) must
  block these links before real users sign in.
- Without the brand CSS, a narrow screen cuts off a long alert. The alert
  goes away after about 8 seconds, and both sign-in choices stay usable.
- The brand covers the dedicated host. authentik keeps the username field
  before Microsoft and asks for the password separately. “Powered by
  authentik” stays: its license allows removal, but 2026.11.1 has no setting
  for it.

### What the brand CSS relies on

authentik 2026.11.1 applies a brand's custom CSS to its pages and inside each
of its components. The [brand blueprint](../../tests/sign-in/authentik/branding.yaml)
uses this to draw the pages like the app's sign-in card. These names are not
a supported interface, so repeat the
[readability checks](../../tests/sign-in/authentik/checks.md#check-readability)
after every upgrade:

- The elements `ak-flow-executor` and its `slug` attribute, `ak-locale-select`
  and `ak-brand-links`.
- PatternFly classes that start with `pf-c-login`, `pf-c-title`, `pf-c-form`,
  `pf-c-button`, `pf-c-empty-state` or `pf-c-alert`.
- authentik's `source-button` and `ak-c-form-static` classes, the
  `primary-content`, `username` and `links` classes beside the latter, and the
  names `source-microsoft`, `login-sources` and `flow-links`.
- Variables that start with `--pf-global--`, `--ak-global--` and
  `--ak-c-locale-select--`.

### Remove the brand

1. Stop the API and the stand-in. Close every trial browser context.
2. Verify that `docker compose ps` lists only `studio-branded-trial`
   services. Run `docker compose down -v`. Delete the temporary directory
   and close the shell.
3. Recreate the [original trial](#run-a-local-trial) with fresh state.
   Verify the issuer is `http://127.0.0.1:18559/application/o/studio/`.
   Check the original sign-in screen, cross-site callback, access and
   logout again.
