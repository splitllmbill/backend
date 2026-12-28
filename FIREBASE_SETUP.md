# Firebase authentication cutover

Uses the same separation as `sivab193/movies-tracker`: Firebase client sign-in,
Firebase ID token sent as Bearer to the API, Firebase Admin verification on the
server. Use a dedicated SplitLLM project; the reference application's project,
users and service-account key are not copied.

## Server configuration

- `FIREBASE_PROJECT_ID`: the selected SplitLLM Firebase project.
- `FIREBASE_SERVICE_ACCOUNT_KEY`: private service-account JSON (raw or base64),
  stored as a Cloudflare API Worker secret. Must match FIREBASE_PROJECT_ID.
- Firebase Admin verifies ID tokens using the configured project and checks
  token revocation/account disablement. Unverified email identities are refused.
  Account deletion uses Admin deletion; missing credentials/failure cannot be
  reported as complete deletion in the Cloudflare deployment.
- Device-code approval stores a verified uid; successful one-time polling returns
  a Firebase custom token. No magic-link/OTP-provider token is stored in Mongo.

The Admin SDK uses server credentials only. Client public settings and Google
OAuth client IDs belong in Flutter configuration, never the Admin key.

## Firebase Console setup

1. Select/create the dedicated Firebase project. Enable Authentication providers
   **Google** and **Email/Password** and set the support email.
2. Register web and Android (`com.splitllm.app`) apps in this SAME project.
3. Add `splitllm.com`, `www.splitllm.com`, `splitllm.pages.dev` and local test
   domains to Authentication → Settings → Authorized domains as needed. Prefer
   the project's `PROJECT.firebaseapp.com` auth domain for web popup handling.
4. Add Android SHA-1 and SHA-256 certificates: local debug, upload signing if
   used, and especially the **Play app-signing certificate**. Refresh the app's
   OAuth configuration afterwards. Native Google sign-in uses the project's
   **Web OAuth client ID** as GOOGLE_WEB_CLIENT_ID.
5. Copy public app settings to Flutter GitHub variables / `.env`. The core
   Firebase configuration is passed explicitly in Dart, so Android does not
   require a checked-in google-services.json or Gradle Google Services plugin.
6. Configure Firebase verification/reset email templates. Password reset uses
   Firebase's hosted action handler; a reset email does not sign the app in.
7. For deferred iOS, register `com.splitllm.app`, supply its app/client IDs and
   set Xcode build setting GOOGLE_REVERSED_CLIENT_ID to the reversed iOS client
   ID used in Info.plist before testing Google sign-in there.

## Existing accounts: required before cutover

Mongo ObjectIds, expenses, memberships and balances do not change. Preserve
existing authentication UIDs when importing auth users into Firebase so Mongo's
`firebaseUid` continues to resolve the same account. Do NOT merge/rebind a live
account merely because a new login claims its email.

Prepare an authorized export of existing auth users. The supplied import helper
accepts an explicit minimal list of uid/email/displayName/emailVerified values;
it never reads the previous auth service or copies password hashes. Dry-run is
the default. Importing passwordless records requires email/password users to
set their Firebase password using a reset email. Verify Google login retains
the imported uid on a staging account before the real cutover.

```bash
python scripts/import_firebase_users.py /private/path/users.json
# After checking the export, backups and target project:
python scripts/import_firebase_users.py /private/path/users.json --apply
```

If the chosen Firebase project already contains the matching original UIDs,
validate them rather than importing duplicates. A different existing Firebase
UID needs an explicit administrator-reviewed mapping migration. Normal login
never performs that mapping. The import helper refuses conflicting uid/email
records. No import, reset-email send or live account changes run in CI.

## Acceptance / rollback

- Verify a Google account, verified email/password signup, reset email, logout,
  refreshed ID token, revoked token, QR login and full account deletion.
- Verify imported users see the same Mongo account, groups, balances and role.
- Deploy API and clients with matching Firebase settings as a coordinated cutover.
  Old auth sessions are not accepted by the Firebase-only backend.
- Keep data backups and the previous client/API release available until accepted;
  do not run destructive user migration as part of a source deployment.

The previous six-digit email OTP UI is removed: supported sign-in choices are
Google, verified email/password and QR/device code. Firebase verification/reset
emails continue to work without a custom OTP implementation.
