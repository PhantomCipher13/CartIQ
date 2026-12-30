/**
 * CartIQ Cloudflare Containers Worker Entrypoint (Phase 2 Blueprint)
 *
 * Bridges incoming HTTPS traffic to the containerized Django + Gunicorn + WhiteNoise
 * runtime backed by an external managed PostgreSQL database (DATABASE_URL).
 *
 * Key architecture guarantees:
 * - Outbound TCP/TLS enabled (`enableInternet = true`) so Django reaches external Postgres.
 * - Worker secrets (`DJANGO_SECRET_KEY`, `DATABASE_URL`, `DJANGO_ALLOWED_HOSTS`,
 *   `DJANGO_CSRF_TRUSTED_ORIGINS`) injected via `wrangler secret put` — never committed.
 * - Readiness probe checks Django's `/health/` endpoint before routing requests.
 */

import { Container } from '@cloudflare/containers';

interface Env {
  CARTIQ_CONTAINER: DurableObjectNamespace<CartiqContainer>;
  DJANGO_SECRET_KEY: string;
  DATABASE_URL: string;
  DJANGO_ALLOWED_HOSTS?: string;
  DJANGO_CSRF_TRUSTED_ORIGINS?: string;
  DJANGO_DEBUG?: string;
  CARTIQ_REQUIRE_POSTGRES?: string;
  CARTIQ_PUBLIC_PREVIEW?: string;
  DJANGO_DB_SSL_REQUIRE?: string;
  DJANGO_SECURE_SSL_REDIRECT?: string;
}

export class CartiqContainer extends Container<Env> {
  defaultPort = 8000;
  sleepAfter = '5m';
  enableInternet = true;

  private async ensureContainerReady(): Promise<void> {
    const container = this.ctx.container;
    if (!container) {
      throw new Error('Container binding is not available on this Durable Object context.');
    }

    if (!container.running) {
      container.start({
        enableInternet: true,
        env: {
          DJANGO_DEBUG: this.env.DJANGO_DEBUG ?? 'False',
          CARTIQ_REQUIRE_POSTGRES: this.env.CARTIQ_REQUIRE_POSTGRES ?? 'True',
          CARTIQ_PUBLIC_PREVIEW: this.env.CARTIQ_PUBLIC_PREVIEW ?? 'False',
          DJANGO_DB_SSL_REQUIRE: this.env.DJANGO_DB_SSL_REQUIRE ?? 'True',
          DJANGO_SECURE_SSL_REDIRECT: this.env.DJANGO_SECURE_SSL_REDIRECT ?? 'True',
          DJANGO_SECRET_KEY: this.env.DJANGO_SECRET_KEY,
          DATABASE_URL: this.env.DATABASE_URL,
          DJANGO_ALLOWED_HOSTS: this.env.DJANGO_ALLOWED_HOSTS ?? '',
          DJANGO_CSRF_TRUSTED_ORIGINS: this.env.DJANGO_CSRF_TRUSTED_ORIGINS ?? '',
        },
      });
    }

    const tcpPort = container.getTcpPort(this.defaultPort);
    for (let attempt = 0; attempt < 50; attempt += 1) {
      try {
        const res = await tcpPort.fetch('http://container/health/', {
          signal: AbortSignal.timeout(1000),
        });
        if (res.ok) return;
      } catch {
        // Container still warming Gunicorn + Django settings
      }
      await new Promise((resolve) => setTimeout(resolve, 200));
    }
    throw new Error('CartIQ container failed to pass /health/ readiness probe within timeout.');
  }

  override async fetch(request: Request): Promise<Response> {
    await this.ensureContainerReady();
    const incomingUrl = new URL(request.url);
    const headers = new Headers(request.headers);
    headers.set('X-Forwarded-Proto', incomingUrl.protocol.replace(':', '') || 'https');
    headers.set('X-Forwarded-Host', incomingUrl.host);

    const proxiedRequest = new Request(request, { headers });
    const tcpPort = this.ctx.container!.getTcpPort(this.defaultPort);
    return tcpPort.fetch(proxiedRequest);
  }
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    // Route traffic to regional stateful container coordinator (sessions live in PostgreSQL)
    const id = env.CARTIQ_CONTAINER.idFromName('cartiq-primary');
    const stub = env.CARTIQ_CONTAINER.get(id);
    return stub.fetch(request);
  },
};
