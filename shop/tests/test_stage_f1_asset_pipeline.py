"""
Stage F1 — Product Art Direction, Scalable Asset Pipeline & Validator Tests.
"""

import json
import tempfile
from pathlib import Path

from django.contrib.auth.models import User
from django.core.management import call_command, CommandError
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from shop.models import Category, Product
from shop.services.asset_validator import validate_catalogue_assets
from shop.services.imagery import (
    CATALOG_MANIFEST_PATH,
    EXPLICIT_SKU_IMAGES,
    get_product_gallery_urls,
    resolve_product_image,
)


def _save_webp(path: Path, size=(960, 720), color=(242, 243, 245)):
    path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new('RGB', size, color=color)
    img.save(path, format='WEBP', quality=90)


class StageF1AssetPipelineTests(TestCase):
    """Verify drop-in SKU asset discovery, manifest alignment, validator & gallery support."""

    @classmethod
    def setUpTestData(cls):
        call_command('import_catalogue', '--csv-dir', 'datasets/expanded', verbosity=0)

    def test_manifest_covers_all_95_skus_all_8_brands_and_8_pilot_skus_across_all_7_categories(self):
        self.assertTrue(CATALOG_MANIFEST_PATH.is_file())
        manifest = json.loads(CATALOG_MANIFEST_PATH.read_text(encoding='utf-8'))

        self.assertEqual(manifest['schema_version'], '1.0')
        pilot_skus = manifest['pilot_skus']
        self.assertEqual(len(pilot_skus), 8)

        by_sku = {entry['sku']: entry for entry in manifest['skus']}
        self.assertEqual(len(by_sku), 95)  # 80 exhibition + 15 academic

        # Verify pilot batch covers ALL 8 brands and ALL 7 categories
        pilot_brands = {by_sku[s]['brand'] for s in pilot_skus}
        pilot_cats = {by_sku[s]['category'] for s in pilot_skus}
        self.assertEqual(pilot_brands, {'NOVA', 'GLYPH', 'FORGE', 'TERRA', 'PULSE', 'ATELIER', 'VOLT', 'ECHO'})
        self.assertEqual(pilot_cats, {'laptops', 'mice', 'bags-cases', 'hubs-adapters', 'storage', 'accessories', 'audio'})

    def test_drop_in_catalog_assets_auto_resolved_without_template_or_db_edits(self):
        nv = Product.objects.get(sku='NV-LP02')
        with tempfile.TemporaryDirectory() as tmp_dir:
            cat_root = Path(tmp_dir)
            _save_webp(cat_root / 'NV-LP02' / 'card.webp', size=(960, 720), color=(240, 240, 242))
            _save_webp(cat_root / 'NV-LP02' / 'thumb.webp', size=(480, 480), color=(235, 236, 240))
            _save_webp(cat_root / 'NV-LP02' / 'hero.webp', size=(1600, 1200), color=(230, 232, 236))
            _save_webp(cat_root / 'NV-LP02' / 'gallery' / '01.webp', size=(1200, 900), color=(220, 222, 226))
            _save_webp(cat_root / 'NV-LP02' / 'gallery' / '02.webp', size=(1200, 900), color=(215, 217, 221))

            card = resolve_product_image(nv, variant='card', catalog_root=cat_root)
            thumb = resolve_product_image(nv, variant='thumb', catalog_root=cat_root)
            hero = resolve_product_image(nv, variant='hero', catalog_root=cat_root)
            gallery = get_product_gallery_urls(nv, catalog_root=cat_root)

            self.assertEqual(card['source'], 'catalog_sku_asset')
            self.assertFalse(card['is_placeholder'])
            self.assertEqual(card['static_path'], 'shop/img/catalog/NV-LP02/card.webp')
            self.assertEqual(thumb['static_path'], 'shop/img/catalog/NV-LP02/thumb.webp')
            self.assertEqual(hero['static_path'], 'shop/img/catalog/NV-LP02/hero.webp')
            self.assertEqual(
                gallery,
                [
                    '/static/shop/img/catalog/NV-LP02/gallery/01.webp',
                    '/static/shop/img/catalog/NV-LP02/gallery/02.webp',
                ],
            )

    def test_live_exhibition_validation_passes_structurally_and_reports_zero_false_photo_credit(self):
        report = validate_catalogue_assets(strict_completed=False)
        self.assertTrue(report['structural_ok'], f"Structural errors: {report['errors']}")
        self.assertEqual(report['db_product_count'], 80)
        # The 8 Stage F2 pilot + 8 Stage F3-B01 + 9 Stage F3-B02 SKUs count as photographed;
        # 55 SVG fallbacks are NEVER counted as photos!
        self.assertEqual(report['photographed_count'], 25)
        self.assertEqual(report['placeholder_count'], 55)
        self.assertEqual(report['duplicate_hashes'], {})

        # Strict mode MUST still fail while 55/80 exhibition SKUs rely on SVG placeholders
        with self.assertRaises(CommandError):
            call_command('validate_assets', '--strict')

    def test_validator_catches_duplicates_corrupted_images_and_oversized_files(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            s_root = Path(tmp_dir) / 'static'
            c_root = s_root / 'shop' / 'img' / 'catalog'
            c_root.mkdir(parents=True, exist_ok=True)
            # Copy required SVGs & legacy images as tiny valid static stubs so base checks only test catalog errors
            for svg_name in ('audio.svg', 'bag.svg', 'cable.svg', 'charger.svg', 'hub.svg', 'laptop.svg', 'mouse.svg', 'storage.svg'):
                sp = s_root / 'shop' / 'img' / svg_name
                sp.parent.mkdir(parents=True, exist_ok=True)
                sp.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"/>', encoding='utf-8')
            for idx, leg_path in enumerate(EXPLICIT_SKU_IMAGES.values()):
                lp = s_root / leg_path
                _save_webp(lp, size=(600 + idx, 450), color=(200 + idx, 200, 200))

            m_data = json.loads(CATALOG_MANIFEST_PATH.read_text(encoding='utf-8'))
            (c_root / 'manifest.json').write_text(json.dumps(m_data), encoding='utf-8')

            # Inject duplicate image content between TWO DIFFERENT SKUs + oversized/undersized broken asset
            dup_bytes_path = c_root / 'NV-LP02' / 'card.webp'
            _save_webp(dup_bytes_path, size=(960, 720), color=(111, 112, 113))
            dup_copy_path = c_root / 'PL-MS02' / 'card.webp'
            dup_copy_path.parent.mkdir(parents=True, exist_ok=True)
            dup_copy_path.write_bytes(dup_bytes_path.read_bytes())

            # Inject undersized thumb + corrupted image + unknown SKU folder
            _save_webp(c_root / 'NV-LP02' / 'thumb.webp', size=(100, 100), color=(10, 10, 10))
            corrupt_path = c_root / 'FG-MS02' / 'card.webp'
            corrupt_path.parent.mkdir(parents=True, exist_ok=True)
            corrupt_path.write_bytes(b'not-a-real-webp')
            _save_webp(c_root / 'UNKNOWN-SKU-99' / 'card.webp', size=(960, 720), color=(99, 99, 99))

            report = validate_catalogue_assets(catalog_root=c_root, manifest_path=c_root / 'manifest.json', static_root=s_root)
            self.assertFalse(report['structural_ok'])
            err_blob = '\n'.join(report['errors'])
            self.assertIn('Duplicate image binary', err_blob)
            self.assertIn('below minimum', err_blob)
            self.assertIn('corrupted', err_blob)
            self.assertIn('UNKNOWN-SKU-99', err_blob)

    def test_honest_1152x864_resolution_and_72_sku_controlled_batch_plan(self):
        manifest = json.loads(CATALOG_MANIFEST_PATH.read_text(encoding='utf-8'))

        # Honest native 1152x864 master/hero recording without artificial upscaling
        std = manifest['studio_standards']
        self.assertEqual(std['master']['actual_native_size'], [1152, 864])
        self.assertFalse(std['master']['upscaled'])
        self.assertEqual(std['hero']['actual_native_size'], [1152, 864])
        self.assertFalse(std['hero']['upscaled'])

        # Controlled 72-SKU Stage F3 batch partition (8-12 per batch, 0 pilot overlap)
        batches = manifest.get('production_batches', [])
        self.assertEqual(len(batches), 8)
        pilot_set = set(manifest['pilot_skus'])
        exhibition_skus = {e['sku'] for e in manifest['skus'] if e.get('dataset') == 'exhibition'}

        queued_all = []
        for batch in batches:
            self.assertTrue(8 <= len(batch['skus']) <= 12, f"Batch {batch['batch_id']} size {len(batch['skus'])} outside 8-12")
            self.assertEqual(batch['count'], len(batch['skus']))
            if batch['batch_id'] in {'F3-B01', 'F3-B02'}:
                self.assertEqual(batch['status'], 'completed')
            else:
                self.assertEqual(batch['status'], 'queued_awaiting_batch_approval')
            queued_all.extend(batch['skus'])

        self.assertEqual(len(queued_all), 72)
        self.assertEqual(len(set(queued_all)), 72)
        self.assertTrue(pilot_set.isdisjoint(set(queued_all)))
        self.assertEqual(pilot_set | set(queued_all), exhibition_skus)

        # Anti-upscaling check: hero exceeding master dimensions must be flagged
        with tempfile.TemporaryDirectory() as tmp_dir:
            s_root = Path(tmp_dir) / 'static'
            c_root = s_root / 'shop' / 'img' / 'catalog'
            m_root = Path(tmp_dir) / 'masters'
            c_root.mkdir(parents=True, exist_ok=True)
            for svg_name in ('audio.svg', 'bag.svg', 'cable.svg', 'charger.svg', 'hub.svg', 'laptop.svg', 'mouse.svg', 'storage.svg'):
                sp = s_root / 'shop' / 'img' / svg_name
                sp.parent.mkdir(parents=True, exist_ok=True)
                sp.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"/>', encoding='utf-8')
            for idx, leg_path in enumerate(EXPLICIT_SKU_IMAGES.values()):
                _save_webp(s_root / leg_path, size=(600 + idx, 450), color=(200 + idx, 200, 200))
            (c_root / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')

            _save_webp(m_root / 'NV-LP02' / 'master.png', size=(1152, 864), color=(240, 240, 240))
            _save_webp(c_root / 'NV-LP02' / 'hero.webp', size=(1600, 1200), color=(240, 240, 240))

            rep = validate_catalogue_assets(
                catalog_root=c_root,
                manifest_path=c_root / 'manifest.json',
                static_root=s_root,
                master_root=m_root,
            )
            self.assertFalse(rep['structural_ok'])
            self.assertTrue(any('artificial upscaling forbidden' in e for e in rep['errors']))
