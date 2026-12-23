"""
Explicit, opt-in local demo account recovery command for CartIQ.

Usage:
    # Exhibition mode (defaults to active CARTIQ_ENV):
    $env:CARTIQ_ENV='exhibition'
    .venv\\Scripts\\python.exe manage.py recover_demo_accounts --confirm

    # Academic mode local test account recovery:
    .venv\\Scripts\\python.exe manage.py recover_demo_accounts --confirm

Safety guarantees:
    - Never resets or drops either SQLite database.
    - Never modifies existing orders, carts, or customer products.
    - Requires explicit `--confirm` flag before making any account updates.
    - Refuses execution when `settings.DEBUG` is False unless `--allow-non-debug`
      is explicitly provided by an operator.
"""

import os
from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError


EXHIBITION_USERNAMES = [
    ('exhibition_coder', 'coder@cartiq.demo.invalid', 'Aarav', 'Developer Booth'),
    ('exhibition_gamer', 'gamer@cartiq.demo.invalid', 'Rohan', 'Gaming Booth'),
    ('exhibition_creator', 'creator@cartiq.demo.invalid', 'Meera', 'Creator Booth'),
]

ACADEMIC_USERNAMES = [
    ('demo_student', 'student@cartiq.demo.invalid', 'CartIQ', 'Student Evaluator'),
]


class Command(BaseCommand):
    help = (
        'Explicit local demo account recovery without resetting databases or '
        'altering orders/carts. Requires --confirm and DEBUG=True by default.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--confirm',
            action='store_true',
            help='Required explicit confirmation before creating or updating demo passwords.',
        )
        parser.add_argument(
            '--env',
            choices=['auto', 'exhibition', 'academic'],
            default='auto',
            help='Target environment account profile (defaults to active settings.CARTIQ_ENV).',
        )
        parser.add_argument(
            '--password',
            type=str,
            default='',
            help='Custom password for recovered demo accounts (overrides env var / dev default).',
        )
        parser.add_argument(
            '--allow-non-debug',
            action='store_true',
            help='Explicit operator override to allow execution when DEBUG=False.',
        )

    def handle(self, *args, **options):
        if not options['confirm']:
            raise CommandError(
                'Refusing silent account mutation. Re-run with --confirm to create or reset '
                'local demo credentials explicitly.'
            )

        if not settings.DEBUG and not options['allow_non_debug']:
            raise CommandError(
                'Refusing demo account recovery while DEBUG=False. Enable local DEBUG mode or pass '
                '--allow-non-debug explicitly.'
            )

        target_env = options['env']
        if target_env == 'auto':
            target_env = getattr(settings, 'CARTIQ_ENV', 'academic')

        custom_pass = (options.get('password') or '').strip()
        if target_env == 'exhibition':
            password = custom_pass or os.environ.get('CARTIQ_EXHIBITION_DEMO_PASSWORD', 'CartIQDemo!27')
            profiles = EXHIBITION_USERNAMES
        else:
            password = custom_pass or os.environ.get('CARTIQ_ACADEMIC_DEMO_PASSWORD', 'CartIQStudent!26')
            profiles = ACADEMIC_USERNAMES

        if len(password) < 8:
            raise CommandError('Password must be at least 8 characters long.')

        created_count = 0
        updated_count = 0

        for username, email, first_name, last_name in profiles:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'email': email,
                    'first_name': first_name,
                    'last_name': last_name,
                    'is_active': True,
                    'is_staff': False,
                    'is_superuser': False,
                },
            )
            user.set_password(password)
            if not user.is_active:
                user.is_active = True
            user.save()
            if created:
                created_count += 1
            else:
                updated_count += 1

        usernames_str = ', '.join(u[0] for u in profiles)
        self.stdout.write(
            self.style.SUCCESS(
                f'[{target_env}] Recovered demo accounts ({usernames_str}): '
                f'{created_count} created, {updated_count} password-updated. '
                f'All orders, carts, and products preserved.'
            )
        )
