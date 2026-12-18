"""
Django management command to validate and ingest CSV catalogue data using Pandas.

Usage:
    .venv/Scripts/python.exe manage.py import_catalogue --dry-run
    .venv/Scripts/python.exe manage.py import_catalogue
    .venv/Scripts/python.exe manage.py import_catalogue --csv-dir datasets/expanded
"""

from pathlib import Path
from django.core.management.base import BaseCommand, CommandError

from shop.models import Product
from shop.services.catalog_importer import import_csv_catalogue


class Command(BaseCommand):
    help = 'Validate and transactionally import CartIQ CSV datasets via Pandas (FR-19).'

    def add_arguments(self, parser):
        parser.add_argument(
            '--csv-dir',
            type=str,
            default='datasets/expanded',
            help='Path to folder containing categories, brands, products, compatibility, and recommendation_rules CSVs.',
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Validate CSV schema, types, and referential integrity without writing to the database.',
        )
        parser.add_argument(
            '--allow-mixed',
            action='store_true',
            help='Allow importing into a DB that already contains legacy academic L1/L2 SKUs (not recommended).',
        )

    def handle(self, *args, **options):
        csv_dir = Path(options['csv_dir'])
        dry_run = options['dry_run']

        if (not dry_run) and (not options.get('allow_mixed')) and Product.objects.filter(sku__in=['L1', 'L2']).exists():
            raise CommandError(
                'Refusing to import expanded CSV products into the preserved 15-product academic database '
                '(would produce a mixed 95-product catalogue). Use `manage.py prepare_exhibition_db` or set '
                'CARTIQ_ENV=exhibition instead.'
            )

        mode = 'DRY-RUN VALIDATION' if dry_run else 'TRANSACTIONAL IMPORT'
        self.stdout.write(f'[{mode}] Reading CSV dataset from {csv_dir} ...')

        result = import_csv_catalogue(csv_dir=csv_dir, dry_run=dry_run)
        if not result['success']:
            for err in result['errors']:
                self.stderr.write(self.style.ERROR(f'  ERROR: {err}'))
            raise CommandError(
                f'CSV validation failed with {len(result["errors"])} error(s). Zero database rows modified.'
            )

        counts = result['counts']
        self.stdout.write(
            self.style.SUCCESS(
                f'Validated {counts["categories"]} categories, {counts["brands"]} brands, '
                f'{counts["products"]} products, {counts["compatibility"]} compatibility pairs, '
                f'{counts["rules"]} recommendation rules.'
            )
        )
        if not dry_run:
            cr = counts['created']
            up = counts['updated']
            self.stdout.write(
                f'Applied atomically — Created: {cr} | Updated: {up} (existing user carts/orders untouched).'
            )
