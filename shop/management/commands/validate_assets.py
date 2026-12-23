"""
Django management command for reproducible SKU asset & placeholder validation.

Usage:
    .venv\\Scripts\\python.exe manage.py validate_assets
    $env:CARTIQ_ENV='exhibition'; .venv\\Scripts\\python.exe manage.py validate_assets --json
    $env:CARTIQ_ENV='exhibition'; .venv\\Scripts\\python.exe manage.py validate_assets --strict
"""

import json
from django.core.management.base import BaseCommand, CommandError

from shop.services.asset_validator import format_validation_summary, validate_catalogue_assets


class Command(BaseCommand):
    help = 'Validate CartIQ SKU imagery assets, manifests, dimensions, duplicates, and placeholder coverage.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--strict',
            action='store_true',
            help='Fail if ANY active database SKU still falls back to an SVG placeholder.',
        )
        parser.add_argument(
            '--json',
            action='store_true',
            help='Emit full machine-readable JSON validation output.',
        )

    def handle(self, *args, **options):
        strict = bool(options.get('strict'))
        report = validate_catalogue_assets(strict_completed=strict)

        if options.get('json'):
            self.stdout.write(json.dumps(report, indent=2))
        else:
            self.stdout.write(format_validation_summary(report))

        if not report['structural_ok']:
            raise CommandError(f"Asset validation failed with {len(report['errors'])} error(s).")
