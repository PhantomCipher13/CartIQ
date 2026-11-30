"""
Compatibility Engine Tests (Module 1).

Tests explicit compatibility records, default deny for unknown pairs,
specification-based rules (dimensions, connectors, interfaces),
and self-compatibility prevention.
"""

from decimal import Decimal
from django.test import TestCase

from shop.models import Category, Product, Compatibility
from shop.services.compatibility import (
    check_compatibility,
    check_spec_compatibility,
    STATUS_COMPATIBLE,
    STATUS_INCOMPATIBLE,
    STATUS_UNKNOWN,
)


class CompatibilityEngineTest(TestCase):
    def setUp(self):
        self.cat_laptop = Category.objects.create(name='Laptops', slug='laptops')
        self.cat_mice = Category.objects.create(name='Mice', slug='mice')
        self.cat_bags = Category.objects.create(name='Bags & Cases', slug='bags-cases')
        self.cat_acc = Category.objects.create(name='Accessories', slug='accessories')

        # Primary L1: 15.6", USB-C + USB-A ports
        self.laptop_l1 = Product.objects.create(
            sku='L1',
            name='NovaBook Pro 15.6 USB-C',
            brand='NovaBook',
            slug='novabook-pro-156',
            category=self.cat_laptop,
            price=Decimal('50000.00'),
            stock=5,
            role=Product.ROLE_PRIMARY,
            attributes={'display_inch': '15.6', 'ports': ['USB-C', 'USB-A']},
        )

        # Primary L2: 13.3", USB-C / Thunderbolt only (no USB-A)
        self.laptop_l2 = Product.objects.create(
            sku='L2',
            name='SwiftBook Air 13.3',
            brand='SwiftBook',
            slug='swiftbook-air-133',
            category=self.cat_laptop,
            price=Decimal('75000.00'),
            stock=3,
            role=Product.ROLE_PRIMARY,
            attributes={'display_inch': '13.3', 'ports': ['USB-C', 'Thunderbolt 4'], 'connectivity': 'usb-c-only'},
        )

        # Accessory M1: USB-A wired mouse
        self.mouse_m1 = Product.objects.create(
            sku='M1',
            name='BasicClick USB-A Mouse',
            brand='BasicClick',
            slug='basicclick-m1',
            category=self.cat_mice,
            price=Decimal('800.00'),
            stock=10,
            role=Product.ROLE_ACCESSORY,
            attributes={'connection': 'USB-A wired'},
        )

        # Accessory B1: 15.6" bag
        self.bag_15 = Product.objects.create(
            sku='B1',
            name='SlimCarry 15.6 Bag',
            brand='SlimCarry',
            slug='slimcarry-156',
            category=self.cat_bags,
            price=Decimal('1200.00'),
            stock=8,
            role=Product.ROLE_ACCESSORY,
            attributes={'fits_inch': '15.6', 'type': 'shoulder bag'},
        )

        # Accessory B3: 13.3" sleeve
        self.sleeve_13 = Product.objects.create(
            sku='B3',
            name='CompactCase 13.3 Sleeve',
            brand='CompactCase',
            slug='compactcase-133',
            category=self.cat_bags,
            price=Decimal('1800.00'),
            stock=6,
            role=Product.ROLE_ACCESSORY,
            attributes={'fits_inch': '13.3', 'type': 'sleeve'},
        )

        # Accessory CB1: Lightning cable
        self.cable_lightning = Product.objects.create(
            sku='CB1',
            name='LightPath Lightning Cable',
            brand='LightPath',
            slug='lightpath-cb1',
            category=self.cat_acc,
            price=Decimal('500.00'),
            stock=20,
            role=Product.ROLE_ACCESSORY,
            attributes={'connector': 'Lightning'},
        )

        # Explicit records:
        Compatibility.objects.create(primary=self.laptop_l1, accessory=self.mouse_m1, allowed=True, reason='Works via USB-A port')
        Compatibility.objects.create(primary=self.laptop_l2, accessory=self.mouse_m1, allowed=False, reason='L2 has no USB-A port')

    def test_explicit_compatible_record(self):
        is_compat, status, reason = check_compatibility(self.laptop_l1, self.mouse_m1)
        self.assertTrue(is_compat)
        self.assertEqual(status, STATUS_COMPATIBLE)
        self.assertIn('Works via USB-A', reason)

    def test_explicit_incompatible_record(self):
        is_compat, status, reason = check_compatibility(self.laptop_l2, self.mouse_m1)
        self.assertFalse(is_compat)
        self.assertEqual(status, STATUS_INCOMPATIBLE)
        self.assertIn('no USB-A port', reason)

    def test_default_deny_for_unknown_relationship(self):
        # Create unlinked accessory with generic specs
        unlinked = Product.objects.create(
            sku='X99',
            name='Unknown Gadget',
            brand='Generic',
            slug='unknown-gadget',
            category=self.cat_acc,
            price=Decimal('999.00'),
            stock=5,
            role=Product.ROLE_ACCESSORY,
            attributes={},
        )
        is_compat, status, reason = check_compatibility(self.laptop_l1, unlinked)
        self.assertFalse(is_compat)
        self.assertEqual(status, STATUS_UNKNOWN)
        self.assertIn('Default Deny', reason)

    def test_spec_dimension_check_bag_too_small(self):
        # 13.3" sleeve with 15.6" laptop without explicit DB record
        is_compat, status, reason = check_compatibility(self.laptop_l1, self.sleeve_13)
        self.assertFalse(is_compat)
        self.assertEqual(status, STATUS_INCOMPATIBLE)
        self.assertIn('too small', reason)

    def test_spec_dimension_check_bag_fits(self):
        # 15.6" bag with 15.6" laptop
        is_compat, status, reason = check_compatibility(self.laptop_l1, self.bag_15)
        self.assertTrue(is_compat)
        self.assertEqual(status, STATUS_COMPATIBLE)
        self.assertIn('fits laptop', reason)

    def test_spec_port_check_lightning_cable_incompatible(self):
        is_compat, status, reason = check_compatibility(self.laptop_l1, self.cable_lightning)
        self.assertFalse(is_compat)
        self.assertEqual(status, STATUS_INCOMPATIBLE)
        self.assertIn('Lightning', reason)

    def test_product_cannot_be_compatible_with_itself(self):
        is_compat, status, _ = check_compatibility(self.laptop_l1, self.laptop_l1)
        self.assertFalse(is_compat)
        self.assertEqual(status, STATUS_INCOMPATIBLE)
