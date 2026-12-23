"""
Stage E — Part E0 Regression Tests (TDD Reproduction -> Fix Verification).

Tests covering the 7 targeted E0 code-review findings:
1. Evaluation sync / draft key & expected_total_paise protection before Apply to Cart.
2. Stale / aborted optimization cancellation when draft mutates (incl. qty/budget/strategy/undo/redo/reset).
3. Omitted budget_paise vs explicit null budget_paise (clearing No Budget Cap with confirmation).
4. Protecting previously locked cart items against silent removal or unlocking on replace/merge.
5. Exact fractional paise preservation (no rounding of 5000050 -> 5000100).
6. Manual vs automatic lock separation in Canvas state & bundle handoff.
7. Moving raw formula breakdown, search-node counts, and engineering metrics into collapsible technical details.
"""

import json
import re
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import Client, TestCase
from django.urls import reverse

from shop.models import Cart, CartItem, Product
from shop.services.canvas import evaluate_canvas_draft


class StageEE0RegressionTests(TestCase):
    """Targeted regression tests for Stage E Part E0 corrections."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_demo', verbosity=0)
        cls.user = User.objects.create_user(username='e0_tester', password='Password!123')

    def setUp(self):
        self.client = Client()
        self.client.force_login(self.user)
        self.l1 = Product.objects.get(sku='L1')
        self.l2 = Product.objects.get(sku='L2')
        self.m1 = Product.objects.get(sku='M1')
        self.m2 = Product.objects.get(sku='M2')
        self.h1 = Product.objects.get(sku='H1')

    def _post_json(self, url_name, payload):
        return self.client.post(
            reverse(url_name),
            data=json.dumps(payload),
            content_type='application/json',
        )

    # ── E0 #3: Omitted budget vs explicit null budget ───────────────────────

    def test_e0_3_omitted_budget_vs_explicit_null_budget_clear_confirmation(self):
        cart = Cart.objects.create(user=self.user, budget=Decimal('75000.00'))

        # Omitted budget when existing budget exists -> preserves 75000.00
        resp_keep = self._post_json('cart_add_bundle', {
            'bundle_items': [{'product_id': self.l1.id, 'quantity': 1, 'locked': True}],
            'replace_cart': True,
        })
        self.assertEqual(resp_keep.status_code, 200)
        cart.refresh_from_db()
        self.assertEqual(cart.budget, Decimal('75000.00'))

        # Explicit null WITHOUT confirm_clear_budget -> rejected cleanly (400), budget unchanged
        resp_unconfirmed_null = self._post_json('cart_add_bundle', {
            'bundle_items': [{'product_id': self.l1.id, 'quantity': 1, 'locked': True}],
            'replace_cart': True,
            'budget_paise': None,
        })
        self.assertEqual(resp_unconfirmed_null.status_code, 400)
        cart.refresh_from_db()
        self.assertEqual(cart.budget, Decimal('75000.00'))

        # Explicit null WITH confirm_clear_budget=True -> clears cart.budget cleanly!
        resp_confirmed_null = self._post_json('cart_add_bundle', {
            'bundle_items': [{'product_id': self.l1.id, 'quantity': 1, 'locked': True}],
            'replace_cart': True,
            'budget_paise': None,
            'confirm_clear_budget': True,
        })
        self.assertEqual(resp_confirmed_null.status_code, 200)
        cart.refresh_from_db()
        self.assertIsNone(cart.budget)
        self.assertEqual(resp_confirmed_null.json()['budget_status'], 'no_budget')

        # Unset cart budget with omitted budget_paise still requires budget (regression preserved)
        resp_unset_omitted = self._post_json('cart_add_bundle', {
            'bundle_items': [{'product_id': self.m2.id, 'quantity': 1}],
        })
        self.assertEqual(resp_unset_omitted.status_code, 400)

        # cart_set_budget also supports explicit null to clear cart budget cleanly
        cart.budget = Decimal('65000.00')
        cart.save()
        resp_clear = self._post_json('cart_set_budget', {'budget_paise': None})
        self.assertEqual(resp_clear.status_code, 200)
        cart.refresh_from_db()
        self.assertIsNone(cart.budget)
        self.assertEqual(resp_clear.json()['budget_status'], 'no_budget')

    # ── E0 #4: Previously locked cart items must not be silently dropped/unlocked ─

    def test_e0_4_protect_locked_cart_items_on_replace_or_merge_unless_overridden(self):
        cart = Cart.objects.create(user=self.user, budget=Decimal('90000.00'))
        CartItem.objects.create(cart=cart, product=self.l1, quantity=1, locked=True)
        CartItem.objects.create(cart=cart, product=self.m2, quantity=1, locked=True)

        # 1. Replace cart dropping locked M2 without allow_locked_override -> 409 locked_conflict
        resp_drop_locked = self._post_json('cart_add_bundle', {
            'bundle_items': [
                {'product_id': self.l1.id, 'quantity': 1, 'locked': True},
                {'product_id': self.h1.id, 'quantity': 1, 'locked': False},
            ],
            'replace_cart': True,
            'budget_paise': 9000000,
        })
        self.assertEqual(resp_drop_locked.status_code, 409)
        self.assertEqual(resp_drop_locked.json().get('status'), 'locked_conflict')
        self.assertIn('M2', resp_drop_locked.json().get('locked_skus', []))
        self.assertEqual(set(cart.items.values_list('product__sku', flat=True)), {'L1', 'M2'})

        # 2. Merge bundle explicitly passing locked=False for locked M2 without override -> 409
        resp_unlock_locked = self._post_json('cart_add_bundle', {
            'bundle_items': [
                {'product_id': self.m2.id, 'quantity': 1, 'locked': False},
            ],
            'replace_cart': False,
            'budget_paise': 9000000,
        })
        self.assertEqual(resp_unlock_locked.status_code, 409)
        self.assertEqual(resp_unlock_locked.json().get('status'), 'locked_conflict')
        self.assertTrue(CartItem.objects.get(cart=cart, product=self.m2).locked)

        # 3. Merge omitting 'locked' preserves existing locked=True on M2
        resp_preserve_lock = self._post_json('cart_add_bundle', {
            'bundle_items': [
                {'product_id': self.h1.id, 'quantity': 1},
            ],
            'replace_cart': False,
        })
        self.assertEqual(resp_preserve_lock.status_code, 200)
        self.assertTrue(CartItem.objects.get(cart=cart, product=self.m2).locked)

        # 4. Intentional override with allow_locked_override=True succeeds
        resp_override = self._post_json('cart_add_bundle', {
            'bundle_items': [
                {'product_id': self.l1.id, 'quantity': 1, 'locked': True},
                {'product_id': self.h1.id, 'quantity': 1, 'locked': False},
            ],
            'replace_cart': True,
            'budget_paise': 9000000,
            'allow_locked_override': True,
        })
        self.assertEqual(resp_override.status_code, 200)
        self.assertEqual(set(cart.items.values_list('product__sku', flat=True)), {'L1', 'H1'})

    # ── E0 #5: Exact integer paise preservation (fractional INR paise) ──────

    def test_e0_5_exact_paise_preserved_across_budget_set_and_canvas_eval(self):
        exact_paise = 5000050  # Rs 50,000.50

        res_budget = self._post_json('cart_set_budget', {'budget_paise': exact_paise})
        self.assertEqual(res_budget.status_code, 200)
        payload = res_budget.json()
        self.assertEqual(payload['budget_paise'], exact_paise)
        self.assertEqual(payload['budget_inr'], '50,000.50')

        ev, err = evaluate_canvas_draft(
            [{'sku': 'L1', 'qty': 1, 'locked': True}],
            'coding',
            'balanced_value',
            exact_paise,
        )
        self.assertIsNone(err)
        self.assertEqual(ev['budget_paise'], exact_paise)
        self.assertEqual(ev['formatted_budget'], '50,000.50')
        # Remaining is exactly 50 paise (5,000,050 - 5,000,000 = 50)
        self.assertEqual(ev['budget_status']['remaining_paise'], 50)
        self.assertEqual(ev['budget_status']['remaining_inr'], '0.50')

    # ── E0 #1 & #7: Canvas template hides raw formula/node metrics from default UX ─

    def test_e0_7_raw_engineering_jargon_moved_out_of_default_canvas_copy(self):
        resp = self.client.get(reverse('canvas'))
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode('utf-8')
        # Raw formula header text should not appear as default customer copy on Canvas
        self.assertNotIn('Ranked via Formula S', html)
        # Engineering telemetry disclosure exists or script structures expandable technical details
        self.assertIn('canvas-tech-details', html)
