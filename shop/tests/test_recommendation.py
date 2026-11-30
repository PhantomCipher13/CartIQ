"""
Recommendation Engine Tests (Module 2 & 4).

Tests:
- Empty cart / no primary device / no budget / over-budget statuses
- BLUEPRINT scoring formula precision (Mouse M2 90.0, Hub H1 90.8)
- Deterministic ranking and tie-breaking
- Hard gates: stock=0, incompatible, unknown, duplicate in cart, price > remaining
- Exact budget boundary conditions (remaining == price accepted, remaining < price rejected)
- Bundle collective affordability
"""

from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase

from shop.models import Category, Product, Cart, CartItem, Compatibility, RecommendationRule
from shop.services.recommendation import get_recommendations


class RecommendationEngineTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='shopper', password='password123')
        self.cart = Cart.objects.create(user=self.user)

        self.cat_laptop = Category.objects.create(name='Laptops', slug='laptops')
        self.cat_mice = Category.objects.create(name='Mice', slug='mice')
        self.cat_hubs = Category.objects.create(name='Hubs', slug='hubs-adapters')
        self.cat_bags = Category.objects.create(name='Bags', slug='bags-cases')

        # Primary Laptop L1: ₹50,000 (5,000,000 paise)
        self.l1 = Product.objects.create(
            sku='L1',
            name='NovaBook Pro 15.6',
            brand='NovaBook',
            slug='novabook-pro-156',
            category=self.cat_laptop,
            price=Decimal('50000.00'),
            stock=5,
            rating=Decimal('4.7'),
            role=Product.ROLE_PRIMARY,
        )

        # Mouse M2: ₹3,000, stock 5, rating 4.5
        self.m2 = Product.objects.create(
            sku='M2',
            name='ErgoSlide Wireless Mouse',
            brand='ErgoSlide',
            slug='ergoslide-m2',
            category=self.cat_mice,
            price=Decimal('3000.00'),
            stock=5,
            rating=Decimal('4.5'),
            role=Product.ROLE_ACCESSORY,
        )

        # Hub H1: ₹1,500, stock 3, rating 4.6
        self.h1 = Product.objects.create(
            sku='H1',
            name='ConnectAll USB-C Hub',
            brand='ConnectAll',
            slug='connectall-h1',
            category=self.cat_hubs,
            price=Decimal('1500.00'),
            stock=3,
            rating=Decimal('4.6'),
            role=Product.ROLE_ACCESSORY,
        )

        # Bag B1: ₹1,200, stock 8, rating 3.8
        self.b1 = Product.objects.create(
            sku='B1',
            name='SlimCarry 15.6 Bag',
            brand='SlimCarry',
            slug='slimcarry-b1',
            category=self.cat_bags,
            price=Decimal('1200.00'),
            stock=8,
            rating=Decimal('3.8'),
            role=Product.ROLE_ACCESSORY,
        )

        # Out-of-stock Bag B2: ₹4,000, stock 0
        self.b2 = Product.objects.create(
            sku='B2',
            name='ProTech Backpack',
            brand='ProTech',
            slug='protech-b2',
            category=self.cat_bags,
            price=Decimal('4000.00'),
            stock=0,
            rating=Decimal('4.6'),
            role=Product.ROLE_ACCESSORY,
        )

        # Incompatible Cable CB1
        self.cb1 = Product.objects.create(
            sku='CB1',
            name='Lightning Cable',
            brand='LightPath',
            slug='lightning-cb1',
            category=self.cat_mice,
            price=Decimal('500.00'),
            stock=10,
            rating=Decimal('3.5'),
            role=Product.ROLE_ACCESSORY,
        )

        # Compatibility
        Compatibility.objects.create(primary=self.l1, accessory=self.m2, allowed=True, reason='Compatible wireless')
        Compatibility.objects.create(primary=self.l1, accessory=self.h1, allowed=True, reason='Compatible USB-C')
        Compatibility.objects.create(primary=self.l1, accessory=self.b1, allowed=True, reason='Compatible fit')
        Compatibility.objects.create(primary=self.l1, accessory=self.b2, allowed=True, reason='Compatible fit')
        Compatibility.objects.create(primary=self.l1, accessory=self.cb1, allowed=False, reason='Incompatible connector')

        # Curated Rules
        RecommendationRule.objects.create(source=self.l1, target=self.m2, priority=90, reason='Top pick mouse')
        RecommendationRule.objects.create(source=self.l1, target=self.h1, priority=80, reason='Essential hub')
        RecommendationRule.objects.create(source=self.l1, target=self.b1, priority=80, reason='Perfect bag')
        RecommendationRule.objects.create(source=self.l1, target=self.b2, priority=85, reason='Pro backpack')

    def test_empty_cart_returns_status(self):
        result = get_recommendations(self.cart)
        self.assertEqual(result['status'], 'empty_cart')
        self.assertEqual(len(result['recommendations']), 0)

    def test_cart_without_primary_returns_status(self):
        # Cart with only an accessory
        CartItem.objects.create(cart=self.cart, product=self.m2, quantity=1)
        self.cart.budget = Decimal('60000.00')
        self.cart.save()

        result = get_recommendations(self.cart)
        self.assertEqual(result['status'], 'no_primary')

    def test_cart_without_budget_returns_status(self):
        CartItem.objects.create(cart=self.cart, product=self.l1, quantity=1)
        self.cart.budget = None
        self.cart.save()

        result = get_recommendations(self.cart)
        self.assertEqual(result['status'], 'no_budget')

    def test_over_budget_cart_returns_status(self):
        CartItem.objects.create(cart=self.cart, product=self.l1, quantity=1)
        # Budget is ₹45,000, but laptop alone is ₹50,000
        self.cart.budget = Decimal('45000.00')
        self.cart.save()

        result = get_recommendations(self.cart)
        self.assertEqual(result['status'], 'over_budget')

    def test_blueprint_worked_example_scoring_and_ranking(self):
        """
        Worked example from BLUEPRINT:
          Cart: L1 (₹50,000), Budget: ₹60,000 -> Remaining: ₹10,000 (1,000,000 paise)
          M2: ₹3,000 (300,000 paise), priority 90, rating 4.5
              C=100, P=90, B=100*(1000000-300000)/1000000=70, R=20*4.5=90
              S = 0.40*100 + 0.25*90 + 0.20*70 + 0.15*90 = 40 + 22.5 + 14 + 13.5 = 90.0
          H1: ₹1,500 (150,000 paise), priority 80, rating 4.6
              C=100, P=80, B=100*(1000000-150000)/1000000=85, R=20*4.6=92
              S = 0.40*100 + 0.25*80 + 0.20*85 + 0.15*92 = 40 + 20 + 17 + 13.8 = 90.8
          H1 score (90.8) > M2 score (90.0) -> H1 ranks ahead of M2!
        """
        CartItem.objects.create(cart=self.cart, product=self.l1, quantity=1)
        self.cart.budget = Decimal('60000.00')
        self.cart.save()

        result = get_recommendations(self.cart)
        self.assertEqual(result['status'], 'ok')
        recs = result['recommendations']

        # Find H1 and M2 in recommendations
        h1_rec = next((r for r in recs if r['sku'] == 'H1'), None)
        m2_rec = next((r for r in recs if r['sku'] == 'M2'), None)

        self.assertIsNotNone(h1_rec)
        self.assertIsNotNone(m2_rec)
        self.assertAlmostEqual(h1_rec['score'], 90.8, places=1)
        self.assertAlmostEqual(m2_rec['score'], 90.0, places=1)

        # H1 must rank higher than M2
        h1_index = recs.index(h1_rec)
        m2_index = recs.index(m2_rec)
        self.assertLess(h1_index, m2_index)

    def test_hard_gates_filter_out_invalid_candidates(self):
        CartItem.objects.create(cart=self.cart, product=self.l1, quantity=1)
        self.cart.budget = Decimal('60000.00')
        self.cart.save()

        result = get_recommendations(self.cart)
        recs_skus = [r['sku'] for r in result['recommendations']]

        # Out-of-stock (B2) must be excluded
        self.assertNotIn('B2', recs_skus)
        self.assertGreater(result['rejected_counts']['out_of_stock'], 0)

        # Incompatible (CB1) must be excluded
        self.assertNotIn('CB1', recs_skus)
        self.assertGreater(result['rejected_counts']['incompatible_or_unknown'], 0)

    def test_duplicate_prevention_already_in_cart(self):
        CartItem.objects.create(cart=self.cart, product=self.l1, quantity=1)
        # Add M2 directly to cart
        CartItem.objects.create(cart=self.cart, product=self.m2, quantity=1)
        self.cart.budget = Decimal('60000.00')
        self.cart.save()

        result = get_recommendations(self.cart)
        recs_skus = [r['sku'] for r in result['recommendations']]

        # M2 is already in cart, must NOT be recommended again
        self.assertNotIn('M2', recs_skus)
        self.assertGreater(result['rejected_counts']['already_in_cart'], 0)

    def test_exact_budget_boundary(self):
        """
        Cart total: ₹50,000 (L1)
        Budget set to exactly ₹51,500 -> remaining is ₹1,500 (price of H1)
        H1 (price == remaining) MUST be accepted.
        M2 (price ₹3,000 > remaining ₹1,500) MUST be rejected.
        """
        CartItem.objects.create(cart=self.cart, product=self.l1, quantity=1)
        self.cart.budget = Decimal('51500.00')
        self.cart.save()

        result = get_recommendations(self.cart)
        recs_skus = [r['sku'] for r in result['recommendations']]

        self.assertIn('H1', recs_skus)
        self.assertNotIn('M2', recs_skus)

    def test_deterministic_ranking(self):
        CartItem.objects.create(cart=self.cart, product=self.l1, quantity=1)
        self.cart.budget = Decimal('60000.00')
        self.cart.save()

        run1 = get_recommendations(self.cart)
        run2 = get_recommendations(self.cart)

        skus1 = [r['sku'] for r in run1['recommendations']]
        skus2 = [r['sku'] for r in run2['recommendations']]
        self.assertEqual(skus1, skus2)

    def test_bundle_generation_collective_affordability(self):
        CartItem.objects.create(cart=self.cart, product=self.l1, quantity=1)
        self.cart.budget = Decimal('60000.00')
        self.cart.save()

        result = get_recommendations(self.cart)
        bundles = result['bundles']

        self.assertIn('budget', bundles)
        self.assertIn('balanced', bundles)
        self.assertIn('premium', bundles)

        # Check that balanced bundle total price <= remaining_paise
        balanced = bundles['balanced']
        self.assertTrue(balanced['feasible'])
        self.assertLessEqual(balanced['total_price_paise'], result['remaining_paise'])
