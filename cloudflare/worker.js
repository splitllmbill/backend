import { DurableObject } from 'cloudflare:workers';

// A stable name limits the initial test deployment to one API instance.
// MongoDB remains the durable store; container disks are disposable.
export class SplitLLMApi extends DurableObject {
  async fetch(request) {
    const container = this.ctx.container;
    if (!container.running) {
      const env = {};
      for (const [key, value] of Object.entries(this.env)) {
        if (typeof value === 'string') env[key] = value;
      }
      container.start({
        image: container.images.base,
        instance: 'basic',
        enableInternet: true,
        env: { ...env, PORT: '8080', RUN_BACKGROUND_JOBS: 'false', REQUIRE_AUTH_DELETION: 'true' },
      });
    }
    await container.setInactivityTimeout(10 * 60 * 1000);
    const port = container.getTcpPort(8080);
    // Retry only readiness, never a user's write: a lost response does not
    // mean a payment/expense failed to commit.
    const deadline = Date.now() + 60_000;
    while (true) {
      try {
        const ready = await port.fetch('http://container/ready', {
          signal: AbortSignal.timeout(5000),
        });
        await ready.body?.cancel();
        if (ready.ok) break;
      } catch { /* Container is still starting. */ }
      if (Date.now() >= deadline) {
        return Response.json({ detail: 'API is starting or unavailable' }, {
          status: 503, headers: { 'Retry-After': '10', 'Cache-Control': 'no-store' },
        });
      }
      await new Promise(resolve => setTimeout(resolve, 500));
    }
    return port.fetch(request);
  }
}

export default {
  fetch(request, env) {
    // The maintenance route is reachable only through the scheduled handler.
    if (new URL(request.url).pathname.startsWith('/internal/')) {
      return new Response('Not found', { status: 404 });
    }
    return env.API.getByName('api').fetch(request);
  },
  async scheduled(_event, env) {
    if (!env.MAINTENANCE_SECRET) throw new Error('MAINTENANCE_SECRET is required');
    const response = await env.API.getByName('api').fetch(new Request(
      'https://container/internal/maintenance', {
        method: 'POST',
        headers: { 'X-Maintenance-Secret': env.MAINTENANCE_SECRET },
      },
    ));
    if (!response.ok) throw new Error(`Maintenance failed: ${response.status}`);
    await response.body?.cancel();
  },
};
