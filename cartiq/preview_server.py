"""
Loopback-only Waitress WSGI entrypoint for CartIQ Phase 1 Public Preview.

Usage:
    .venv/Scripts/python.exe -m cartiq.preview_server --port 8000
"""

import argparse
import os
import sys

from django.core.exceptions import ImproperlyConfigured


def main(argv=None):
    parser = argparse.ArgumentParser(description='Run CartIQ read-only preview on Waitress (127.0.0.1 only).')
    parser.add_argument('--port', type=int, default=8000, help='Localhost TCP port (1024-65535).')
    parser.add_argument('--threads', type=int, default=4, help='Waitress worker thread count.')
    args = parser.parse_args(argv)

    if args.port < 1024 or args.port > 65535:
        raise SystemExit('Port must be between 1024 and 65535.')

    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'cartiq.settings_preview')
    os.environ['CARTIQ_PUBLIC_PREVIEW'] = 'True'
    os.environ['DJANGO_DEBUG'] = 'False'
    os.environ['CARTIQ_ADMIN_ENABLED'] = 'False'

    from cartiq.wsgi import application
    from django.conf import settings
    from waitress import serve

    if not getattr(settings, 'CARTIQ_PUBLIC_PREVIEW', False) or settings.DEBUG:
        raise ImproperlyConfigured('Refusing to start preview server without strict read-only DEBUG=False settings.')

    print(f'Starting CartIQ Waitress Preview strictly on http://127.0.0.1:{args.port}/ (Ctrl+C to stop)')
    serve(
        application,
        listen=f'127.0.0.1:{args.port}',
        threads=args.threads,
        expose_tracebacks=False,
        ident='CartIQ-Preview',
        trusted_proxy='127.0.0.1',
        trusted_proxy_count=1,
        trusted_proxy_headers={'x-forwarded-proto', 'x-forwarded-host', 'x-forwarded-for'},
        clear_untrusted_proxy_headers=True,
    )


if __name__ == '__main__':
    main(sys.argv[1:])
