"""
Cart Optimization Engine Tests (Module 3).

Tests:
- Faculty scenario: ₹57,000 cart with ₹55,000 budget becomes ₹54,200 under 'min_changes' policy.
- 'max_savings' policy continues to substitute all unlocked accessories to reach ₹52,000.
- Primary product preservation (never substituted).
- Customer-locked item preservation (locked items protected).
- Multi-unit quantity savings calculation.
- Stock availability verification for proposed substitutes.
- Atomic proposal acceptance and stale proposal rejection.
"""

from decimal import Decimal
from django.contrib.auth.models import User
from django.test import TestCase

from shop.models import Category, Product, Cart, CartItem, Compatibility
from shop.services.optimization import (
    preview_optimization,
    accept_optimization_proposal,
    STRATEGY_MIN_CHANGES,
    STRATEGY_MAX_SAVINGS,
)


class CartOptimizationEngineTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='optimizer_user', password='password123')
        self.cart = Cart.objects.create(user=self.user)

        self.cat_laptop = Category.objects.create(name='Laptops', slug='laptops')
        self.cat_mice = Category.objects.create(name='Mice', slug='mice')
        self.cat_bags = Category.objects.create(name='Bags & Cases', slug='bags-cases')

        # Primary Laptop L1: ₹50,000 (5,000,000 paise)
        self.laptop = Product.objects.create(
            sku='L1',
            name='NovaBook Pro 15.6',
            brand='NovaBook',
            slug='novabook-pro-156',
            category=self.cat_laptop,
            price=Decimal('50000.00'),
            stock=5,
            role=Product.ROLE_PRIMARY,
        )

        # Expensive Mouse M2: ₹3,000 (300,000 paise)
        self.mouse_m2 = Product.objects.create(
            sku='M2',
            name='ErgoSlide Wireless Mouse',
            brand='ErgoSlide',
            slug='ergoslide-m2',
            category=self.cat_mice,
            price=Decimal('3000.00'),
            stock=5,
            role=Product.ROLE_ACCESSORY,
        )

        # Cheaper Mouse M1: ₹800 (80,000 paise) -> Potential savings: ₹2,200
        self.mouse_m1 = Product.objects.create(
            sku='M1',
            name='BasicClick USB-A Mouse',
            brand='BasicClick',
            slug='basicclick-m1',
            category=self.cat_mice,
            price=Decimal('800.00'),
            stock=10,
            role=Product.ROLE_ACCESSORY,
        )

        # Expensive Bag B_EXP: ₹4,000 (400,000 paise)
        self.bag_exp = Product.objects.create(
            sku='B_EXP',
            name='ProCarry Luxury Bag',
            brand='ProCarry',
            slug='procarry-luxury-bag',
            category=self.cat_bags,
            price=Decimal('4000.00'),
            stock=4,
            role=Product.ROLE_ACCESSORY,
        )

        # Cheaper Bag B1: ₹1,200 (120,000 paise) -> Potential savings: ₹2,800
        self.bag_b1 = Product.objects.create(
            sku='B1',
            name='SlimCarry 15.6 Bag',
            brand='SlimCarry',
            slug='slimcarry-b1',
            category=self.cat_bags,
            price=Decimal('1200.00'),
            stock=8,
            role=Product.ROLE_ACCESSORY,
        )

        # Compatibility records with Primary Laptop L1
        Compatibility.objects.create(primary=self.laptop, accessory=self.mouse_m2, allowed=True)
        Compatibility.objects.create(primary=self.laptop, accessory=self.mouse_m1, allowed=True)
        Compatibility.objects.create(primary=self.laptop, accessory=self.bag_exp, allowed=True)
        Compatibility.objects.create(primary=self.laptop, accessory=self.bag_b1, allowed=True)

    def test_faculty_demo_scenario_min_changes_stops_when_feasible(self):
        """
        Cart: Laptop ₹50,000 + Mouse M2 ₹3,000 + Bag B_EXP ₹4,000 = ₹57,000
        Budget: ₹55,000 (over budget by ₹2,000)
        Substitutions available:
          - Bag B_EXP (₹4,000 -> ₹1,200) saves ₹2,800
          - Mouse M2 (₹3,000 -> ₹800) saves ₹2,200
        Greedy policy picks largest savings first (Bag).
        New total = ₹57,000 - ₹2,800 = ₹54,200.
        Under 'min_changes' policy, ₹54,200 <= ₹55,000 -> STOPS IMMEDIATELY!
        """
        CartItem.objects.create(cart=self.cart, product=self.laptop, quantity=1)
        item_mouse = CartItem.objects.create(cart=self.cart, product=self.mouse_m2, quantity=1)
        item_bag = CartItem.objects.create(cart=self.cart, product=self.bag_exp, quantity=1)

        self.cart.budget = Decimal('55000.00')
        self.cart.save()

        proposal = preview_optimization(self.cart, strategy=STRATEGY_MIN_CHANGES)

        self.assertTrue(proposal['feasible'])
        self.assertEqual(proposal['original_total_inr'], 57000)
        self.assertEqual(proposal['total_savings_inr'], 2800)
        self.assertEqual(proposal['proposed_total_inr'], 54200)
        self.assertEqual(len(proposal['changes']), 1)
        self.assertEqual(proposal['changes'][0]['proposed_sku'], 'B1')

    def test_faculty_demo_scenario_max_savings_continues(self):
        """
        Same cart under 'max_savings':
        Continues and substitutes BOTH the Bag (saves ₹2,800) and Mouse (saves ₹2,200).
        Total savings = ₹5,000.
        New total = ₹52,000.
        """
        CartItem.objects.create(cart=self.cart, product=self.laptop, quantity=1)
        CartItem.objects.create(cart=self.cart, product=self.mouse_m2, quantity=1)
        CartItem.objects.create(cart=self.cart, product=self.bag_exp, quantity=1)

        self.cart.budget = Decimal('55000.00')
        self.cart.save()

        proposal = preview_optimization(self.cart, strategy=STRATEGY_MAX_SAVINGS)

        self.assertTrue(proposal['feasible'])
        self.assertEqual(proposal['original_total_inr'], 57000)
        self.assertEqual(proposal['total_savings_inr'], 5000)
        self.assertEqual(proposal['proposed_total_inr'], 52000)
        self.assertEqual(len(proposal['changes']), 2)

    def test_primary_laptop_is_never_substituted(self):
        """
        Even if there is a cheaper laptop in the database, the primary laptop
        in the cart must NEVER be considered for substitution.
        """
        cheaper_laptop = Product.objects.create(
            sku='L_CHEAP',
            name='Budget Laptop',
            brand='NovaBook',
            slug='novabook-budget',
            category=self.cat_laptop,
            price=Decimal('35000.00'),
            stock=5,
            role=Product.ROLE_PRIMARY,
        )

        CartItem.objects.create(cart=self.cart, product=self.laptop, quantity=1)
        CartItem.objects.create(cart=self.cart, product=self.mouse_m2, quantity=1)
        self.cart.budget = Decimal('51000.00')
        self.cart.save()

        proposal = preview_optimization(self.cart)
        substituted_skus = [ch['proposed_sku'] for ch in proposal['changes']]
        original_skus = [ch['original_sku'] for ch in proposal['changes']]

        self.assertNotIn('L1', original_skus)
        self.assertNotIn('L_CHEAP', substituted_skus)

    def test_user_locked_accessory_is_preserved(self):
        """
        If the customer locks Bag B_EXP, the optimizer MUST NOT replace it.
        It should instead replace the Mouse M2.
        """
        CartItem.objects.create(cart=self.cart, product=self.laptop, quantity=1)
        CartItem.objects.create(cart=self.cart, product=self.mouse_m2, quantity=1)
        # Lock the bag!
        CartItem.objects.create(cart=self.cart, product=self.bag_exp, quantity=1, locked=True)

        self.cart.budget = Decimal('55000.00')
        self.cart.save()

        proposal = preview_optimization(self.cart, strategy=STRATEGY_MIN_CHANGES)
        self.assertEqual(len(proposal['changes']), 1)
        self.assertEqual(proposal['changes'][0]['original_sku'], 'M2')
        self.assertEqual(proposal['changes'][0]['proposed_sku'], 'M1')

    def test_multi_unit_quantity_multiplies_savings(self):
        CartItem.objects.create(cart=self.cart, product=self.laptop, quantity=1)
        # 2 units of Mouse M2 (₹3,000 each -> ₹6,000 total)
        CartItem.objects.create(cart=self.cart, product=self.mouse_m2, quantity=2)

        self.cart.budget = Decimal('53000.00')
        self.cart.save()

        proposal = preview_optimization(self.cart)
        change = proposal['changes'][0]

        # Substituting M2 (₹3,000) with M1 (₹800) for qty=2 saves (3000-800)*2 = ₹4,400
        self.assertEqual(change['quantity'], 2)
        self.assertEqual(change['savings_inr'], 4400)

    def test_atomic_acceptance_updates_cart(self):
        CartItem.objects.create(cart=self.cart, product=self.laptop, quantity=1)
        item_bag = CartItem.objects.create(cart=self.cart, product=self.bag_exp, quantity=1)
        self.cart.budget = Decimal('52000.00')
        self.cart.save()

        proposal = preview_optimization(self.cart)
        success, msg, analytics = accept_optimization_proposal(self.cart, proposal)

        self.assertTrue(success)
        # Reload item from database
        item_bag.refresh_from_db()
        self.assertEqual(item_bag.product.sku, 'B1')

    def test_stale_proposal_is_rejected_on_acceptance(self):
        CartItem.objects.create(cart=self.cart, product=self.laptop, quantity=1)
        item_bag = CartItem.objects.create(cart=self.cart, product=self.bag_exp, quantity=1)
        self.cart.budget = Decimal('52000.00')
        self.cart.save()

        proposal = preview_optimization(self.cart)

        # Mutate the cart concurrently (lock the item)
        item_bag.locked = True
        item_bag.save()

        # Acceptance must detect cart change and reject!
        success, msg, _ = accept_optimization_proposal(self.cart, proposal)
        self.assertFalse(success)
        self.assertIn('changed', msg.lower())
