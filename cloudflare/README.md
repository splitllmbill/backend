# Cloudflare API deployment and cutover

Target: Cloudflare Pages (Flutter website), a Worker / Container (existing
FastAPI API), and Cron Trigger (hourly reminders and recurring expenses).
MongoDB Atlas, Firebase Auth, OpenRouter and email remain external services. No data
migration is needed. Containers requires Workers Paid: confirm plan and spend.

## Setup

1. Install Node 22+ and Docker; start Docker. Run `npm ci` in the repo root.
2. Run `npx wrangler login` with the account owning splitllm.com.
3. Set Worker secrets with `npx wrangler secret put NAME` (interactive input;
   never put credentials in committed files or chat):
   - `MONGODB_URI`, `FIREBASE_PROJECT_ID`, `FIREBASE_SERVICE_ACCOUNT_KEY`.
   - `MAINTENANCE_SECRET`: a new long random secret for scheduled work.
   - `OPENROUTER_API_KEY`; choose `OPENROUTER_TEXT_MODEL` and
     `OPENROUTER_RECEIPT_MODEL` later, then enable AI in admin settings.
     See `OPENROUTER_SETUP.md`. No model is chosen automatically.
   - Email credentials (`ZEPTOMAIL_TOKEN` or `ZOHO_MAIL_PASSWORD`) for the
     provider selected in DB-backed admin settings; enable email there.
   - Other enabled feature settings from `.env.example`. Leave PayPal disabled
     for the initial mobile test.
   Wrangler may prompt to create the Worker on first secret provisioning.
   For bulk setup, copy `cloudflare/secrets.example.json` to a local file ending
   `.secrets.json` (gitignored), fill it privately, remove unused provider keys
   and upload with `npx wrangler secret bulk PATH`. Never upload placeholders.
4. `npm run deploy` builds the Dockerfile and deploys the Worker/container.
   Wait for provisioning; check the new workers.dev `/ready` URL.
5. Workers & Pages → splitllm-api → Settings → Domains & Routes: add
   `api.splitllm.com` as a Custom Domain. Verify HTTPS and `/ready` again.

Only string bindings are forwarded to the container. Secrets stay server-side.
Validate Atlas network access for Cloudflare egress. Restart containers after
changing secrets so running processes reload them. No deploy reads the old host.

## CI

Add repository secrets `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` with
permissions for this Worker, Containers, Durable Objects and schedules. Set
repo variable `API_HEALTH_URL` to the new workers.dev origin initially, then
`https://api.splitllm.com`. Use the `production` environment's review gate
during initial cutover. Tests precede deployment; readiness must pass.

## Scheduling

Initial cutover is deployed with `INITIALIZE_DATABASE=false` and no Cron
Triggers. Startup only connects/pings and reads settings; it does not seed,
create indexes or remove legacy fields. Existing database data and indexes are
preserved. Enable scheduling only after separately accepting its database writes.

The Cron Trigger at minute 17 each hour wakes the stable API container and
POSTs `/internal/maintenance` using `MAINTENANCE_SECRET`. The public Worker
rejects `/internal/*`; the API also verifies the secret. Authentication-record deletion must succeed before account cleanup on
Cloudflare (`REQUIRE_AUTH_DELETION=true`). In-container loops
are disabled on Cloudflare so sleeping instances do not lose scheduled work.
Existing database claims deduplicate recurring work. Check scheduled invocation
logs, one real reminder email and a due recurring expense after an idle period.

## Acceptance and retirement

- [ ] New Cloudflare `/ready` reports database connected.
- [ ] Sign in, read existing groups, create/edit/delete a test expense.
- [ ] Send invitation/reset emails and test mobile callbacks.
- [ ] Test text/receipt AI, UPI handoff and full account deletion.
- [ ] Verify scheduled reminders/recurring expenses exactly once after idle.
- [ ] Set Flutter repo `API_BASE_URL=https://api.splitllm.com`, redeploy Pages
      and build the signed AAB using the same value.
- [ ] Verify public privacy/terms/delete-account pages and support mailbox.
- [ ] Record the good Cloudflare deployment/image. Roll back to this version
      if a subsequent deploy fails. Never automatically replay write requests.
- [ ] After cutover passes, delete/disable the old provider's app, schedules,
      registry images and credentials in its console; remove its GitHub secret
      and verify billing stops. Privately export needed configuration first.
- [ ] Check installed APKs, repo variables, webhooks and `/version` do not
      reference the retired host; rebuild old test APKs.

Tracked old deployment scripts and CI are removed. Remote resources and billing
are not deleted by source changes. The bot has a separate API/linking gate;
see its `CLOUDFLARE.md`.

Reference: https://developers.cloudflare.com/containers/get-started/

Firebase console setup and UID-preserving migration are required before the
auth cutover; see `FIREBASE_SETUP.md`. Do not reuse another app's project keys.
