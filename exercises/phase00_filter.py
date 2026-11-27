"""
CartIQ — Phase 00 standalone exercise
======================================
Purpose : Teach core Python data structures and algorithm design
          BEFORE introducing Django or any web framework.
Status  : Instructional exercise, NOT production code.
          Labels: fictional products, synthetic prices and ratings.

Run tests:
    C:\\Python311\\python.exe -m unittest exercises/phase00_filter.py -v

Concepts demonstrated
─────────────────────
  list   – ordered catalogue of product dictionaries
  dict   – each product is a dict; cart maps SKU → quantity
  set    – O(1) membership test for "already in cart"
  function – pure functions that accept input and return output
  try/except – validate inputs without crashing the program
  determinism – same input always produces the same ranked output
  hard constraints – stock, compatibility, budget: fail any → reject
"""

import unittest

# ─────────────────────────────────────────────────────────────────────────────
# SECTION 1 — Fictional demo catalogue
# All prices are in PAISE (1 INR = 100 paise) so we can use exact integers.
# Example: ₹800 mouse = 80_000 paise.
# Data is synthetic/fictional; for academic demonstration only.
# ─────────────────────────────────────────────────────────────────────────────

PRODUCTS = [
    {
        "sku": "M1",
        "name": "BasicClick USB-A Mouse",
        "category": "mouse",
        "price_paise": 80_000,       # ₹800
        "stock": 10,
        "rating": 4.0,
        "role": "accessory",
    },
    {
        "sku": "M2",
        "name": "ErgoSlide Wireless Mouse",
        "category": "mouse",
        "price_paise": 300_000,      # ₹3,000
        "stock": 5,
        "rating": 4.5,
        "role": "accessory",
    },
    {
        "sku": "B1",
        "name": "SlimCarry 15.6 Bag",
        "category": "bag",
        "price_paise": 120_000,      # ₹1,200
        "stock": 8,
        "rating": 3.8,
        "role": "accessory",
    },
    {
        "sku": "B2",
        "name": "ProTech Backpack",
        "category": "bag",
        "price_paise": 400_000,      # ₹4,000
        "stock": 0,                  # OUT OF STOCK — hard gate
        "rating": 4.6,
        "role": "accessory",
    },
    {
        "sku": "H1",
        "name": "ConnectAll USB-C Hub",
        "category": "hub",
        "price_paise": 150_000,      # ₹1,500
        "stock": 3,
        "rating": 4.6,
        "role": "accessory",
    },
    {
        "sku": "CB1",
        "name": "LightPath Lightning Cable",
        "category": "cable",
        "price_paise": 50_000,       # ₹500
        "stock": 20,
        "rating": 3.5,
        "role": "accessory",
    },
    {
        "sku": "L1",
        "name": "NovaBook Pro 15.6 USB-C Laptop",
        "category": "laptop",
        "price_paise": 5_000_000,    # ₹50,000
        "stock": 4,
        "rating": 4.7,
        "role": "primary",
    },
]

# ─────────────────────────────────────────────────────────────────────────────
# SECTION 2 — Compatibility rules
# A set of (primary_sku, accessory_sku) pairs that are EXPLICITLY allowed.
# If a pair is NOT in this set → incompatible/unknown → REJECT.
# "Default deny" means unknown = not compatible.
# ─────────────────────────────────────────────────────────────────────────────

COMPATIBLE_PAIRS = {
    ("L1", "M1"),   # USB-A Mouse works with L1
    ("L1", "M2"),   # Wireless mouse works with L1
    ("L1", "B1"),   # 15.6 bag fits L1
    ("L1", "H1"),   # USB-C hub works with L1
    # NOTE: ("L1", "CB1") is intentionally absent — Lightning cable incompatible
    # NOTE: ("L1", "B2") is absent in rules — but B2 is out of stock anyway
}

# ─────────────────────────────────────────────────────────────────────────────
# SECTION 3 — Recommendation rules
# Maps (primary_sku, accessory_sku) → priority score 0–100.
# A higher priority means the administrator curated it as more relevant.
# ─────────────────────────────────────────────────────────────────────────────

RECOMMENDATION_RULES = {
    ("L1", "M1"): {"priority": 70, "reason": "Essential USB-A mouse for everyday use"},
    ("L1", "M2"): {"priority": 90, "reason": "Wireless ergonomic mouse — top pick for L1"},
    ("L1", "B1"): {"priority": 80, "reason": "Perfectly sized bag for 15.6-inch laptop"},
    ("L1", "H1"): {"priority": 85, "reason": "USB-C hub expands connectivity of L1"},
}


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 4 — Pure helper functions
# These functions do NOT touch any external state; same input → same output.
# ─────────────────────────────────────────────────────────────────────────────

def compute_cart_total(cart: dict, products_by_sku: dict) -> int:
    """
    Return the cart total in paise as an integer.

    Parameters
    ----------
    cart : dict
        Maps SKU (str) → quantity (int).  e.g. {'L1': 1}
    products_by_sku : dict
        Maps SKU (str) → product dict (must contain 'price_paise').

    Returns
    -------
    int
        Sum of price_paise * quantity for every cart item.

    Raises
    ------
    ValueError
        If a SKU in cart is not found in products_by_sku,
        or if quantity is not a positive integer.
    """
    if not cart:
        raise ValueError("Cart is empty; cannot compute total.")

    total = 0
    for sku, qty in cart.items():
        if sku not in products_by_sku:
            raise ValueError(f"Unknown SKU in cart: '{sku}'")
        if not isinstance(qty, int) or qty < 1:
            raise ValueError(f"Quantity for {sku} must be a positive integer, got {qty!r}")
        total += products_by_sku[sku]["price_paise"] * qty
    return total


def compute_score(priority: int, price_paise: int, remaining_paise: int, rating: float) -> float:
    """
    Compute a weighted ranking score (0–100 scale, dimensionless).

    Formula (from BLUEPRINT.md):
        C  = 100   (compatibility gate already passed — constant for all eligible)
        P  = priority            [0, 100]  administrator-curated relevance
        B  = 100 * (remaining - price) / remaining   favours cheaper items
        R  = 20 * rating         rating ∈ [0, 5]  → R ∈ [0, 100]
        S  = 0.40*C + 0.25*P + 0.20*B + 0.15*R

    NOTE: Score is a heuristic ranking number, NOT a probability.
          Float arithmetic is used only for this dimensionless score,
          never for monetary values.

    Parameters
    ----------
    priority : int     Administrator-set priority, 0–100.
    price_paise : int  Item price in paise.
    remaining_paise : int  Budget minus cart total, in paise. Must be > 0.
    rating : float     Product rating, 0.0–5.0.

    Returns
    -------
    float  Score in range roughly [0, 100].
    """
    C = 100.0
    P = float(priority)
    B = 100.0 * (remaining_paise - price_paise) / remaining_paise
    R = 20.0 * rating
    return 0.40 * C + 0.25 * P + 0.20 * B + 0.15 * R


def filter_accessories(
    primary_sku: str,
    cart: dict,
    budget_paise: int,
    products: list,
    compatible_pairs: set,
    recommendation_rules: dict,
) -> dict:
    """
    Filter and rank accessory candidates for a primary product.

    Hard constraints (any failure → reject — no exceptions):
        1. Product must be an accessory (role == 'accessory')
        2. Not already in cart
        3. stock >= 1
        4. Compatible with primary (pair must be in compatible_pairs)
        5. Has a curated recommendation rule for this primary
        6. price_paise <= remaining_paise  (individually affordable)

    After filtering, items are scored and sorted deterministically:
        Primary key   : score DESCENDING
        Secondary key : price_paise ASCENDING   (cheaper wins tie)
        Tertiary key  : sku ASCENDING           (alphabetical — stable)

    Parameters
    ----------
    primary_sku : str
        SKU of the primary product already in cart.
    cart : dict
        Maps SKU → quantity.  Primary product is in here.
    budget_paise : int
        Customer's total budget in paise.  Must be > 0.
    products : list
        List of product dicts (the full catalogue).
    compatible_pairs : set
        Set of (primary_sku, accessory_sku) tuples.
    recommendation_rules : dict
        Maps (primary_sku, accessory_sku) → {priority, reason}.

    Returns
    -------
    dict with keys:
        'accepted'   : list of dicts — ranked, up to 5, with score + reason
        'rejected'   : list of dicts — every rejected item with its reason
        'cart_total_paise'   : int
        'remaining_paise'    : int
        'budget_paise'       : int
    """
    # ── Input validation ────────────────────────────────────────────────────
    if budget_paise <= 0:
        raise ValueError(f"Budget must be a positive integer (paise), got {budget_paise}")
    if not cart:
        raise ValueError("Cart is empty; add a primary product first.")
    if primary_sku not in cart:
        raise ValueError(f"Primary SKU '{primary_sku}' not found in cart.")

    # ── Build a lookup dict: SKU → product  (O(N) once) ────────────────────
    # Using a dict for O(1) lookups instead of scanning the list repeatedly.
    products_by_sku: dict = {p["sku"]: p for p in products}

    # ── Compute cart total and remaining budget ─────────────────────────────
    cart_total_paise = compute_cart_total(cart, products_by_sku)
    remaining_paise = budget_paise - cart_total_paise

    # ── Build set of SKUs already in cart (O(1) membership test) ───────────
    cart_skus: set = set(cart.keys())

    accepted = []
    rejected = []

    for product in products:
        sku = product["sku"]
        name = product["name"]

        # Gate 1: must be an accessory
        if product.get("role") != "accessory":
            rejected.append({"sku": sku, "name": name, "reason": "not an accessory product"})
            continue

        # Gate 2: not already in cart — O(1) set lookup
        if sku in cart_skus:
            rejected.append({"sku": sku, "name": name, "reason": "already in cart"})
            continue

        # Gate 3: must have stock
        if product["stock"] < 1:
            rejected.append({"sku": sku, "name": name, "reason": "out of stock"})
            continue

        # Gate 4: must have an explicit compatibility record with this primary
        pair = (primary_sku, sku)
        if pair not in compatible_pairs:
            rejected.append({"sku": sku, "name": name, "reason": "incompatible or unknown compatibility with primary"})
            continue

        # Gate 5: must have a curated recommendation rule for this primary
        rule = recommendation_rules.get(pair)
        if rule is None:
            rejected.append({"sku": sku, "name": name, "reason": "no curated recommendation rule"})
            continue

        # Gate 6: must be individually affordable
        if product["price_paise"] > remaining_paise:
            rejected.append({
                "sku": sku,
                "name": name,
                "reason": (
                    f"price ₹{product['price_paise'] // 100:,} exceeds "
                    f"remaining ₹{remaining_paise // 100:,}"
                ),
            })
            continue

        # ── All gates passed: compute score ─────────────────────────────────
        score = compute_score(
            priority=rule["priority"],
            price_paise=product["price_paise"],
            remaining_paise=remaining_paise,
            rating=product["rating"],
        )

        accepted.append({
            "sku": sku,
            "name": name,
            "price_paise": product["price_paise"],
            "price_inr": product["price_paise"] // 100,
            "score": round(score, 2),
            "priority": rule["priority"],
            "rating": product["rating"],
            "reason": rule["reason"],
            "score_breakdown": {
                "C (compatibility)": 100,
                "P (priority)": rule["priority"],
                "B (budget score)": round(100 * (remaining_paise - product["price_paise"]) / remaining_paise, 2),
                "R (rating score)": round(20 * product["rating"], 2),
                "formula": "0.40*C + 0.25*P + 0.20*B + 0.15*R",
            },
        })

    # ── Sort deterministically ──────────────────────────────────────────────
    # Primary: score descending (highest first)
    # Secondary: price ascending (cheaper wins tie)
    # Tertiary: SKU ascending (alphabetical — stable final tie-breaker)
    accepted.sort(key=lambda item: (-item["score"], item["price_paise"], item["sku"]))

    return {
        "accepted": accepted[:5],       # top 5
        "rejected": rejected,
        "cart_total_paise": cart_total_paise,
        "remaining_paise": remaining_paise,
        "budget_paise": budget_paise,
    }


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 5 — Manual demo trace
# Run this block directly to see the algorithm in action.
# ─────────────────────────────────────────────────────────────────────────────

def demo():
    """Print a readable trace of the filter for the demo scenario."""
    # Cart: 1 × L1 laptop (₹50,000), Budget: ₹60,000
    cart = {"L1": 1}
    budget_paise = 6_000_000      # ₹60,000

    result = filter_accessories(
        primary_sku="L1",
        cart=cart,
        budget_paise=budget_paise,
        products=PRODUCTS,
        compatible_pairs=COMPATIBLE_PAIRS,
        recommendation_rules=RECOMMENDATION_RULES,
    )

    print("=" * 60)
    print("CartIQ Phase 00 — Demo Filter Trace")
    print("=" * 60)
    print(f"Cart total : ₹{result['cart_total_paise'] // 100:,}")
    print(f"Budget     : ₹{result['budget_paise'] // 100:,}")
    print(f"Remaining  : ₹{result['remaining_paise'] // 100:,}")
    print()

    print("── ACCEPTED (ranked) ──")
    for i, item in enumerate(result["accepted"], start=1):
        print(f"  #{i} {item['sku']:4s} {item['name']:<35s} ₹{item['price_inr']:>6,}  score={item['score']}")
        bd = item["score_breakdown"]
        print(f"       C={bd['C (compatibility)']}, P={bd['P (priority)']}, "
              f"B={bd['B (budget score)']}, R={bd['R (rating score)']}  → {bd['formula']}")
        print(f"       Reason: {item['reason']}")

    print()
    print("── REJECTED ──")
    for item in result["rejected"]:
        print(f"  ✗ {item['sku']:4s} {item['name']:<35s} Reason: {item['reason']}")


# ─────────────────────────────────────────────────────────────────────────────
# SECTION 6 — Tests
# Real tests using Python's built-in unittest module.
# Run with: C:\Python311\python.exe -m unittest exercises/phase00_filter.py -v
# ─────────────────────────────────────────────────────────────────────────────

class TestComputeCartTotal(unittest.TestCase):
    """Tests for compute_cart_total()."""

    def setUp(self):
        """Build a small lookup dict used by multiple tests."""
        self.products_by_sku = {p["sku"]: p for p in PRODUCTS}

    def test_single_item_total(self):
        """One laptop at ₹50,000 → 5,000,000 paise."""
        cart = {"L1": 1}
        self.assertEqual(compute_cart_total(cart, self.products_by_sku), 5_000_000)

    def test_two_items_total(self):
        """Laptop ₹50,000 + mouse ₹800 × 2 = ₹51,600 → 5,160,000 paise."""
        cart = {"L1": 1, "M1": 2}
        self.assertEqual(compute_cart_total(cart, self.products_by_sku), 5_160_000)

    def test_unknown_sku_raises(self):
        """An SKU that doesn't exist in the catalogue must raise ValueError."""
        cart = {"FAKE99": 1}
        with self.assertRaises(ValueError):
            compute_cart_total(cart, self.products_by_sku)

    def test_empty_cart_raises(self):
        """An empty cart dict must raise ValueError."""
        with self.assertRaises(ValueError):
            compute_cart_total({}, self.products_by_sku)

    def test_negative_quantity_raises(self):
        """Quantity of -1 must raise ValueError."""
        with self.assertRaises(ValueError):
            compute_cart_total({"L1": -1}, self.products_by_sku)

    def test_zero_quantity_raises(self):
        """Quantity of 0 must raise ValueError."""
        with self.assertRaises(ValueError):
            compute_cart_total({"L1": 0}, self.products_by_sku)


class TestComputeScore(unittest.TestCase):
    """Tests for compute_score() — verify the BLUEPRINT formula."""

    def test_mouse_m2_score(self):
        """
        BLUEPRINT worked example:
            remaining ₹10,000 (1,000,000 paise), mouse M2 ₹3,000 (300,000 paise)
            priority 90, rating 4.5
            C=100, P=90, B=100*(1000000-300000)/1000000=70, R=20*4.5=90
            S = 0.40*100 + 0.25*90 + 0.20*70 + 0.15*90
              = 40 + 22.5 + 14 + 13.5 = 90.0
        """
        score = compute_score(
            priority=90,
            price_paise=300_000,
            remaining_paise=1_000_000,
            rating=4.5,
        )
        self.assertAlmostEqual(score, 90.0, places=2)

    def test_hub_h1_score(self):
        """
        BLUEPRINT worked example:
            remaining ₹10,000, hub ₹1,500 (150,000 paise), P=80, rating 4.6
            B=100*(1000000-150000)/1000000=85, R=20*4.6=92
            S = 40 + 20 + 17 + 13.8 = 90.8
        """
        score = compute_score(
            priority=80,
            price_paise=150_000,
            remaining_paise=1_000_000,
            rating=4.6,
        )
        self.assertAlmostEqual(score, 90.8, places=2)

    def test_handbook_exercise_score(self):
        """
        LEARNING_HANDBOOK exercise:
            price ₹2,000 (200,000 paise), remaining ₹10,000 (1,000,000 paise)
            priority 80, rating 4.0
            C=100, P=80, B=80, R=80
            S = 40 + 20 + 16 + 12 = 88.0
        """
        score = compute_score(
            priority=80,
            price_paise=200_000,
            remaining_paise=1_000_000,
            rating=4.0,
        )
        self.assertAlmostEqual(score, 88.0, places=2)


class TestFilterAccessories(unittest.TestCase):
    """Integration tests for filter_accessories()."""

    def _run(self, cart, budget_paise, **overrides):
        """Helper — run filter with demo data."""
        kwargs = dict(
            primary_sku="L1",
            cart=cart,
            budget_paise=budget_paise,
            products=PRODUCTS,
            compatible_pairs=COMPATIBLE_PAIRS,
            recommendation_rules=RECOMMENDATION_RULES,
        )
        kwargs.update(overrides)
        return filter_accessories(**kwargs)

    # ── Happy path ──────────────────────────────────────────────────────────

    def test_accepted_items_pass_all_gates(self):
        """With plenty of budget, at least H1 and M2 must appear in accepted."""
        result = self._run(cart={"L1": 1}, budget_paise=6_000_000)
        accepted_skus = {item["sku"] for item in result["accepted"]}
        self.assertIn("H1", accepted_skus)
        self.assertIn("M2", accepted_skus)

    def test_out_of_stock_item_rejected(self):
        """B2 (stock=0) must always appear in rejected with 'out of stock'."""
        result = self._run(cart={"L1": 1}, budget_paise=6_000_000)
        rejected_skus = {item["sku"]: item for item in result["rejected"]}
        self.assertIn("B2", rejected_skus)
        self.assertIn("stock", rejected_skus["B2"]["reason"])

    def test_incompatible_item_rejected(self):
        """CB1 (Lightning cable) has no compatibility rule → rejected."""
        result = self._run(cart={"L1": 1}, budget_paise=6_000_000)
        rejected_skus = {item["sku"]: item for item in result["rejected"]}
        self.assertIn("CB1", rejected_skus)
        self.assertIn("incompatible", rejected_skus["CB1"]["reason"])

    def test_primary_product_rejected_as_not_accessory(self):
        """L1 is a primary (laptop), so it must appear in rejected."""
        result = self._run(cart={"L1": 1}, budget_paise=6_000_000)
        rejected_skus = {item["sku"] for item in result["rejected"]}
        self.assertIn("L1", rejected_skus)

    # ── Budget boundary ─────────────────────────────────────────────────────

    def test_zero_remaining_no_accepted(self):
        """
        Cart total equals budget → remaining = 0 → all accessories over budget.
        Budget = ₹50,000 exactly (cart = 1× L1 at ₹50,000).
        """
        result = self._run(cart={"L1": 1}, budget_paise=5_000_000)
        self.assertEqual(result["remaining_paise"], 0)
        self.assertEqual(result["accepted"], [])

    def test_exact_price_boundary_accepted(self):
        """
        An item whose price equals remaining_paise exactly must be ACCEPTED
        (price <= remaining is the gate, so equality passes).
        Budget set so remaining = 80,000 paise = price of M1 exactly.
        Cart: L1(₹50,000) → remaining = budget - 5,000,000
        We want remaining = 80,000 → budget = 5,080,000
        """
        result = self._run(cart={"L1": 1}, budget_paise=5_080_000)
        accepted_skus = {item["sku"] for item in result["accepted"]}
        self.assertIn("M1", accepted_skus)

    def test_one_paise_below_price_rejected(self):
        """
        If remaining = price - 1 paise, item must be REJECTED.
        M1 price = 80,000 paise.  remaining = 79,999 → rejected.
        budget = 5,000,000 + 79,999 = 5,079,999 paise
        """
        result = self._run(cart={"L1": 1}, budget_paise=5_079_999)
        rejected_skus = {item["sku"] for item in result["rejected"]}
        self.assertIn("M1", rejected_skus)

    # ── Determinism ─────────────────────────────────────────────────────────

    def test_ranking_is_deterministic(self):
        """Running filter twice with identical inputs must produce identical order."""
        cart = {"L1": 1}
        budget = 6_000_000
        result1 = self._run(cart=cart, budget_paise=budget)
        result2 = self._run(cart=cart, budget_paise=budget)
        self.assertEqual(
            [item["sku"] for item in result1["accepted"]],
            [item["sku"] for item in result2["accepted"]],
        )

    # ── Invalid input ───────────────────────────────────────────────────────

    def test_zero_budget_raises(self):
        """Budget of 0 must raise ValueError — not silently return empty list."""
        with self.assertRaises(ValueError):
            self._run(cart={"L1": 1}, budget_paise=0)

    def test_negative_budget_raises(self):
        """Negative budget must raise ValueError."""
        with self.assertRaises(ValueError):
            self._run(cart={"L1": 1}, budget_paise=-100)

    def test_empty_cart_raises(self):
        """Empty cart must raise ValueError."""
        with self.assertRaises(ValueError):
            self._run(cart={}, budget_paise=6_000_000)

    def test_primary_sku_not_in_cart_raises(self):
        """primary_sku not present in cart must raise ValueError."""
        with self.assertRaises(ValueError):
            self._run(cart={"M1": 1}, budget_paise=6_000_000, primary_sku="L1")

    # ── Duplicate prevention ─────────────────────────────────────────────────

    def test_already_in_cart_rejected(self):
        """M1 already in cart must appear in rejected with 'already in cart'."""
        result = self._run(cart={"L1": 1, "M1": 1}, budget_paise=6_000_000)
        rejected_skus = {item["sku"]: item for item in result["rejected"]}
        self.assertIn("M1", rejected_skus)
        self.assertIn("already in cart", rejected_skus["M1"]["reason"])


if __name__ == "__main__":
    # Running as a script → show the demo trace, then run the tests.
    demo()
    print()
    print("=" * 60)
    print("Running tests …")
    print("=" * 60)
    unittest.main(argv=[""], verbosity=2, exit=False)
