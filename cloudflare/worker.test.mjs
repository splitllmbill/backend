import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

// Inject only the platform base class. Exercise the actual exported handlers.
const source = (await readFile(new URL('./worker.js', import.meta.url), 'utf8'))
  .replace("import { DurableObject } from 'cloudflare:workers';",
    'class DurableObject { constructor(ctx, env) { this.ctx = ctx; this.env = env; } }');
const { default: worker, SplitLLMApi } = await import(
  `data:text/javascript;base64,${Buffer.from(source).toString('base64')}`);

test('public traffic cannot invoke maintenance, even with its secret', async () => {
  const response = await worker.fetch(new Request('https://api/internal/maintenance', {
    method: 'POST', headers: { 'X-Maintenance-Secret': 'secret' },
  }), {});
  assert.equal(response.status, 404);
});

test('scheduled work uses the private binding and fails on an API error', async () => {
  let received;
  const env = {
    MAINTENANCE_SECRET: 'cron-secret',
    API: { getByName(name) {
      assert.equal(name, 'api');
      return { async fetch(request) { received = request; return new Response('ok'); } };
    } },
  };
  await worker.scheduled({}, env);
  assert.equal(received.method, 'POST');
  assert.equal(received.headers.get('X-Maintenance-Secret'), 'cron-secret');
  await assert.rejects(worker.scheduled({}, {}), /MAINTENANCE_SECRET/);
  env.API.getByName = () => ({ fetch: async () => new Response('', { status: 503 }) });
  await assert.rejects(worker.scheduled({}, env), /503/);
});

test('cold start forwards config but never bindings; write is sent once', async () => {
  const requests = [];
  let start;
  const container = {
    running: false, images: { base: 'test-image' },
    start(options) { start = options; this.running = true; },
    async setInactivityTimeout(ms) { assert.equal(ms, 600000); },
    getTcpPort(port) {
      assert.equal(port, 8080);
      return { async fetch(request) {
        requests.push(request);
        return new Response('ok');
      } };
    },
  };
  const api = new SplitLLMApi({ container }, { MONGODB_URI: 'secret', API: {} });
  const request = new Request('https://api/db/expense', { method: 'POST', body: '{}' });
  await api.fetch(request);
  assert.equal(start.env.MONGODB_URI, 'secret');
  assert.equal(start.env.RUN_BACKGROUND_JOBS, 'false');
  assert.equal(start.env.API, undefined);
  assert.equal(start.enableInternet, true);
  assert.equal(requests.filter(r => r === request).length, 1);
});

test('failed user writes are never retried', async () => {
  let writes = 0;
  const container = {
    running: true,
    async setInactivityTimeout() {},
    getTcpPort() { return { async fetch(request) {
      if (typeof request === 'string') return new Response('ready');
      writes++;
      throw new Error('response lost');
    } }; },
  };
  const api = new SplitLLMApi({ container }, {});
  await assert.rejects(api.fetch(new Request('https://api/db/expense', { method: 'POST' })));
  assert.equal(writes, 1);
});
