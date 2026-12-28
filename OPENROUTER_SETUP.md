# OpenRouter configuration

OpenRouter replaces the previous AI provider for both supported tasks:
expense text → structured expense JSON, receipt image → structured receipt JSON.
It does not handle authentication or store app data.

## Credentials and model choices

Set server-side `OPENROUTER_API_KEY` as a Cloudflare API Worker secret.
The same key serves both tasks. Never put it in Flutter, browser configuration
or client `.env` assets. No model is chosen automatically:

| Setting | Task |
|---|---|
| `OPENROUTER_TEXT_MODEL` | Expense descriptions / personal expense assistant |
| `OPENROUTER_RECEIPT_MODEL` | Receipt photos; choose a model accepting image input |

Both model settings start empty. You can store the key now and choose model IDs
later. Missing key/model fails before a network request. No fallback model or
automatic provider substitution is configured by this app.

After selecting models, enable `llmEnabled` in DB-backed admin site settings
(the initial environment seed is `LLM_ENABLED`). Existing DB settings override
that seed. Text prompts remain versioned in `db.prompts`; receipt parsing has a
built-in prompt when no receipt prompt exists.

## Runtime overrides

Admins can choose models without rebuilding clients using:

```http
PUT /db/admin/models/active
Authorization: Bearer <admin-session-token>
Content-Type: application/json

{"activeModel":"YOUR_OPENROUTER_MODEL_ID","task":"text"}
```

Use `task: "receipt"` for receipt extraction. Omitting task preserves the existing
text-selection API. Model ID must be nonempty. These selections are stored in
`settings / llm_settings` tagged `provider: "openrouter"`. Old provider selections
are deliberately ignored; unset tasks use the corresponding environment model.
`GET /llm/active-model` reports both choices. Credentials never enter Mongo or
model-selection responses.

## Before offering AI to testers

- Configure the key and task model IDs, restart the API container, then test
  text parsing and a real receipt independently.
- Test invalid key, insufficient credits/rate limits and unavailable model.
- Confirm prompts, images and keys are not logged or returned in error bodies.
- Review selected providers' data policies and routing settings; update privacy
  disclosures to reflect the providers actually used. No universal training or
  retention promise is implied by the router integration.

Tests use mocked HTTP transport; no paid inference is run by tests.

References:
- https://openrouter.ai/docs/api/reference/overview
- https://openrouter.ai/docs/guides/overview/multimodal/image-understanding
