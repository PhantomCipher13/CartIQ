"""
Read-only Public Preview enforcement middleware for CartIQ (Phase 1 Safe Preview).

When settings.CARTIQ_PUBLIC_PREVIEW is True, requests are verified against an explicit
HTTP method and path allowlist:
  - /admin/... is always rejected with 404 Not Found.
  - Authentication, registration, checkout, orders, analytics, and cart DB mutation
    endpoints are rejected with 403 Forbidden (JSON for API/XHR requests, HTML banner page for browser GETs).
  - Read-only public routes (/, /products/, /products/<slug>/, /canvas/, /setup/builder/,
    /cart/ read-only demo, /cart/overlay/, /recommendations/, /health/, /static/...)
    and the 4 explicitly stateless anonymous POST computation APIs remain available.
"""

import re
from django.conf import settings
from django.http import HttpResponseForbidden, HttpResponseNotFound, JsonResponse


_ALLOWED_GET_EXACT = frozenset({
    '/',
    '/favicon.ico',
    '/products/',
    '/canvas/',
    '/setup/builder/',
    '/cart/',
    '/cart/overlay/',
    '/recommendations/',
    '/health/',
})

_ALLOWED_GET_REGEXES = (
    re.compile(r'^/products/[A-Za-z0-9_-]+/$'),
)

_ALLOWED_POST_EXACT = frozenset({
    '/canvas/evaluate/',
    '/canvas/optimize/',
    '/setup/builder/optimize/',
    '/setup/builder/compare/',
})

_API_PREFIXES = (
    '/cart/add',
    '/cart/update',
    '/cart/remove',
    '/cart/swap',
    '/cart/budget',
    '/cart/lock',
    '/cart/optimize',
    '/cart/bundle',
    '/checkout/confirm',
    '/canvas/',
    '/setup/builder/optimize',
    '/setup/builder/compare',
)


def _wants_json(request) -> bool:
    accept = request.headers.get('Accept', '')
    if 'application/json' in accept:
        return True
    path = request.path or '/'
    return request.method != 'GET' and any(path.startswith(p) for p in _API_PREFIXES)


class PublicPreviewReadOnlyMiddleware:
    """Strict default-deny allowlist guard active ONLY when CARTIQ_PUBLIC_PREVIEW=True."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not getattr(settings, 'CARTIQ_PUBLIC_PREVIEW', False):
            return self.get_response(request)

        path = request.path or '/'
        method = request.method.upper()
        static_url = getattr(settings, 'STATIC_URL', '/static/') or '/static/'

        # 1. Admin is never accessible in public preview
        if path == '/admin' or path.startswith('/admin/'):
            return HttpResponseNotFound('Not found')

        # 2. Static assets handled cleanly by WhiteNoise on safe methods
        if path.startswith(static_url) and method in ('GET', 'HEAD', 'OPTIONS'):
            return self.get_response(request)

        # 3. Safe read-only allowlisted pages & stateless read endpoints
        if method in ('GET', 'HEAD', 'OPTIONS'):
            if path in _ALLOWED_GET_EXACT or any(rx.match(path) for rx in _ALLOWED_GET_REGEXES):
                return self.get_response(request)

        # 4. Explicitly allowlisted stateless POST optimization/evaluation APIs
        if method == 'POST' and path in _ALLOWED_POST_EXACT:
            return self.get_response(request)

        # 5. Default-deny everything else (auth, registration, cart writes, checkout, orders, unknown POSTs)
        msg = (
            'Public preview is strictly read-only. Accounts, admin, cart persistence, '
            'and checkout are disabled in preview mode.'
        )
        if _wants_json(request) or method != 'GET':
            return JsonResponse(
                {
                    'status': 'error',
                    'preview_read_only': True,
                    'message': msg,
                },
                status=403,
            )

        html = (
            '<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Read-Only Public Preview — CartIQ</title>'
            '<style>body{font-family:system-ui,-apple-system,sans-serif;background:#f8fafc;color:#0f172a;'
            'margin:0;padding:48px 16px}.box{max-width:560px;margin:0 auto;background:#fff;border:1px solid #e2e8f0;'
            'border-radius:12px;padding:32px}a{color:#2563eb;text-decoration:none;font-weight:600}</style>'
            '</head><body><main class="box">'
            '<p style="font-size:12px;text-transform:uppercase;letter-spacing:.08em;color:#475569;margin:0 0 8px">'
            'CartIQ Public Read-Only Preview</p>'
            '<h1 style="margin:0 0 12px;font-size:22px">Action disabled in public preview</h1>'
            f'<p style="color:#475569;line-height:1.5">{msg}</p>'
            '<p style="margin:24px 0 0"><a href="/">Return to Homepage</a> &middot; '
            '<a href="/products/">Catalogue</a> &middot; <a href="/canvas/">Interactive Canvas</a></p>'
            '</main></body></html>'
        )
        return HttpResponseForbidden(html)
