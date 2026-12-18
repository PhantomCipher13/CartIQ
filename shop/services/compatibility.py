"""
CartIQ Compatibility Engine (Module 1).

Enforces explicit administrator-curated compatibility rules and
specification-based compatibility verification.

Non-negotiable architectural rule:
    Default Deny: If a compatibility relationship cannot be verified
    (explicitly permitted or verified via spec rules), it is UNKNOWN
    and therefore INCOMPATIBLE. We never recommend untested combinations.

Status constants:
    STATUS_COMPATIBLE   — explicit positive record or verified match
    STATUS_INCOMPATIBLE — explicit negative record or specification conflict
    STATUS_UNKNOWN      — no relationship found (treated as incompatible)
"""

from typing import Tuple, Dict, Any, Optional, Iterable
from shop.models import Product, Compatibility

STATUS_COMPATIBLE = 'compatible'
STATUS_INCOMPATIBLE = 'incompatible'
STATUS_UNKNOWN = 'unknown'


def _safe_float(value: Any) -> Optional[float]:
    """Safely parse numeric attribute values, returning None for malformed strings."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def check_spec_compatibility(primary: Product, accessory: Product) -> Tuple[Optional[bool], str]:
    """
    Evaluate specification-based rules from product attributes JSON.
    Returns (allowed_bool_or_None, reason).
    If specs are insufficient to decide, returns (None, 'Insufficient specifications').
    """
    p_attrs: Dict[str, Any] = primary.attributes or {}
    a_attrs: Dict[str, Any] = accessory.attributes or {}

    # 1. Bag vs Laptop dimensions
    # Bag attributes: {"fits_inch": "15.6", "type": "sleeve"|"backpack"}
    # Laptop attributes: {"display_inch": "15.6"}
    if primary.category.slug == 'laptops' and accessory.category.slug == 'bags-cases':
        laptop_inch = _safe_float(p_attrs.get('display_inch'))
        bag_inch = _safe_float(a_attrs.get('fits_inch'))

        if laptop_inch and bag_inch:
            if bag_inch < laptop_inch:
                return False, f"Bag size ({bag_inch}\") is too small for laptop ({laptop_inch}\")."
            if bag_inch > laptop_inch + 1.5:
                return False, f"Bag size ({bag_inch}\") is excessively loose for laptop ({laptop_inch}\")."
            return True, f"Bag ({bag_inch}\") fits laptop display size ({laptop_inch}\")."

    # 2. Port / Interface compatibility
    # Laptop attributes: {"ports": ["USB-C", "USB-A"], "connectivity": "usb-c-only"}
    # Accessory attributes: {"interface": "USB-C", "connection": "USB-A wired", "connector": "Lightning"}
    laptop_ports = p_attrs.get('ports', [])
    if isinstance(laptop_ports, str):
        laptop_ports = [laptop_ports]
    usb_protocols = p_attrs.get('usb_protocols', [])
    if isinstance(usb_protocols, str):
        usb_protocols = [usb_protocols]

    # Cable / connector check
    connector = a_attrs.get('connector')
    if connector == 'Lightning':
        if 'Lightning' not in laptop_ports:
            return False, "Laptop does not have a Lightning port; requires USB-C or USB-A."

    # Protocol & Display Alt-Mode checks (do NOT assume USB-C physical plug implies TB4/DP!)
    required_protocol = a_attrs.get('required_protocol', '')
    if required_protocol == 'Thunderbolt 4' or a_attrs.get('requires_thunderbolt') is True:
        if 'Thunderbolt 4' not in laptop_ports and 'Thunderbolt 4' not in usb_protocols and 'Thunderbolt' not in laptop_ports:
            return False, "Accessory requires Thunderbolt 4, which this laptop does not support."

    if a_attrs.get('requires_dp_alt_mode') is True:
        if 'DP Alt Mode' not in usb_protocols and 'Thunderbolt 4' not in usb_protocols and 'Thunderbolt 4' not in laptop_ports:
            return False, "Accessory requires USB-C DisplayPort Alt Mode video output, not supported by this laptop."

    # Direct connection check
    connection = a_attrs.get('connection') or a_attrs.get('interface')
    if connection:
        conn_lower = str(connection).lower()
        if 'usb-a' in conn_lower and 'USB-A' not in laptop_ports:
            # Check if laptop is USB-C only
            if p_attrs.get('connectivity') == 'usb-c-only' or ('USB-A' not in laptop_ports):
                return False, "Accessory requires USB-A, but laptop has only USB-C/Thunderbolt ports."

    # 3. Charger power delivery & wattage adequacy check
    # Laptop attributes: {"min_charge_w": 65, "pd_supported": True, "ports": [...]}
    # Charger attributes: {"power_w": 45, "interface": "USB-C"}
    if accessory.category.slug == 'accessories' and 'power_w' in a_attrs:
        charger_interface = a_attrs.get('interface')
        charger_w = _safe_float(a_attrs.get('power_w'))
        if charger_interface == 'USB-C':
            if 'USB-C' not in laptop_ports:
                return False, "Charger uses USB-C, but laptop lacks USB-C charging."
            if p_attrs.get('pd_supported') is False:
                return False, "Laptop uses proprietary DC power input and does not support USB-C Power Delivery."
            min_charge_w = _safe_float(p_attrs.get('min_charge_w') or p_attrs.get('pd_input_w'))
            if charger_w is not None and min_charge_w is not None and charger_w < min_charge_w:
                return False, f"Charger output ({int(charger_w)}W) is below laptop minimum requirement ({int(min_charge_w)}W)."

    # 4. Audio (wired 3.5mm, USB-A, Bluetooth) check
    if accessory.category.slug == 'audio':
        audio_conn = str(a_attrs.get('connection') or a_attrs.get('interface') or '').lower()
        if '3.5mm' in audio_conn and p_attrs.get('has_35mm') is False:
            return False, "Wired 3.5mm headset is incompatible: laptop omits a 3.5mm audio jack."
        if 'bluetooth' in audio_conn and 'usb' not in audio_conn and p_attrs.get('bluetooth') in (False, 'none'):
            return False, "Bluetooth audio accessory cannot pair: laptop lacks Bluetooth support."
        if 'usb-a' in audio_conn and 'USB-A' not in laptop_ports:
            return False, "USB-A headset requires a USB-A port."

    # 5. Printer and cartridge specification rule example
    if primary.category.slug == 'printers' and accessory.category.slug == 'cartridges':
        supported_cartridges = p_attrs.get('supported_cartridges', [])
        cartridge_model = a_attrs.get('cartridge_model')
        if cartridge_model:
            if cartridge_model in supported_cartridges:
                return True, f"Cartridge {cartridge_model} is supported by printer {primary.name}."
            else:
                return False, f"Cartridge {cartridge_model} is not supported by printer {primary.name}."

    return None, "Specifications insufficient for definitive automated decision."


def _resolve_compatibility_decision(
    primary: Product,
    accessory: Product,
    explicit_record: Optional[Tuple[bool, str]],
) -> Tuple[bool, str, str]:
    """
    Shared pure compatibility resolution logic used by both live DB lookups
    and request-scoped bulk-loaded compatibility maps.
    """
    if primary.pk is not None and primary.pk == accessory.pk:
        return False, STATUS_INCOMPATIBLE, "A product cannot be an accessory to itself."

    if primary.role != Product.ROLE_PRIMARY:
        return False, STATUS_INCOMPATIBLE, f"{primary.name} is not a primary product."

    if accessory.role != Product.ROLE_ACCESSORY:
        return False, STATUS_INCOMPATIBLE, f"{accessory.name} is not an accessory."

    # Step 1: Explicit DB record
    if explicit_record is not None:
        allowed, reason = explicit_record
        if allowed:
            return True, STATUS_COMPATIBLE, reason or "Explicitly marked compatible by administrator."
        return False, STATUS_INCOMPATIBLE, reason or "Explicitly marked incompatible by administrator."

    # Step 2: Spec-based check
    spec_allowed, spec_reason = check_spec_compatibility(primary, accessory)
    if spec_allowed is True:
        return True, STATUS_COMPATIBLE, f"Verified compatible by specification: {spec_reason}"
    if spec_allowed is False:
        return False, STATUS_INCOMPATIBLE, f"Incompatible by specification: {spec_reason}"

    # Step 3: Default Deny
    return False, STATUS_UNKNOWN, "No verified compatibility relationship on record (Default Deny)."


def load_compatibility_map(
    primary_ids: Iterable[int],
    accessory_ids: Optional[Iterable[int]] = None,
) -> Dict[Tuple[int, int], Tuple[bool, str]]:
    """
    Bulk-load explicit Compatibility records for the given product IDs in a single query.
    Intended strictly for request-scoped lookups (never a stale global cache).
    """
    p_ids = [pid for pid in primary_ids if pid is not None]
    if not p_ids:
        return {}
    qs = Compatibility.objects.filter(primary_id__in=p_ids)
    if accessory_ids is not None:
        a_ids = [aid for aid in accessory_ids if aid is not None]
        if not a_ids:
            return {}
        qs = qs.filter(accessory_id__in=a_ids)
    return {
        (p_id, a_id): (bool(allowed), reason or '')
        for p_id, a_id, allowed, reason in qs.values_list('primary_id', 'accessory_id', 'allowed', 'reason')
    }


class RequestCompatibilityChecker:
    """
    Request-scoped compatibility evaluator backed by one bulk SQLite load
    and an ephemeral per-request memoization dictionary.
    """

    def __init__(
        self,
        products: Iterable[Product],
        explicit_map: Optional[Dict[Tuple[int, int], Tuple[bool, str]]] = None,
    ):
        product_list = list(products)
        if explicit_map is None:
            p_ids = {p.pk for p in product_list if p.pk is not None and p.role == Product.ROLE_PRIMARY}
            a_ids = {p.pk for p in product_list if p.pk is not None and p.role == Product.ROLE_ACCESSORY}
            explicit_map = load_compatibility_map(p_ids, a_ids)
        self._explicit_map = explicit_map
        self._memo: Dict[Tuple[int, int], Tuple[bool, str, str]] = {}

    def check(self, primary: Product, accessory: Product) -> Tuple[bool, str, str]:
        """Evaluate and memoize (is_compatible, status, reason) within this request."""
        p_id = primary.pk
        a_id = accessory.pk
        if p_id is not None and a_id is not None:
            cached = self._memo.get((p_id, a_id))
            if cached is not None:
                return cached
        explicit = self._explicit_map.get((p_id, a_id)) if (p_id is not None and a_id is not None) else None
        result = _resolve_compatibility_decision(primary, accessory, explicit)
        if p_id is not None and a_id is not None:
            self._memo[(p_id, a_id)] = result
        return result

    def is_compatible(self, primary: Product, accessory: Product) -> bool:
        """Fast boolean helper returning True only when explicitly or spec-verified compatible."""
        return self.check(primary, accessory)[0]


def check_compatibility(primary: Product, accessory: Product) -> Tuple[bool, str, str]:
    """
    Determine compatibility between a primary product and an accessory against live DB state.

    Precedence:
    1. Explicit curated database record in Compatibility table.
    2. Specification check if no explicit record or to provide additional validation.
    3. Default Deny: unknown relationship is rejected.

    Returns:
        (is_compatible: bool, status: str, explanation: str)
    """
    if primary.pk is not None and primary.pk == accessory.pk:
        return False, STATUS_INCOMPATIBLE, "A product cannot be an accessory to itself."

    if primary.role != Product.ROLE_PRIMARY:
        return False, STATUS_INCOMPATIBLE, f"{primary.name} is not a primary product."

    if accessory.role != Product.ROLE_ACCESSORY:
        return False, STATUS_INCOMPATIBLE, f"{accessory.name} is not an accessory."

    compat_record = Compatibility.objects.filter(primary=primary, accessory=accessory).first()
    explicit = (compat_record.allowed, compat_record.reason or '') if compat_record is not None else None
    return _resolve_compatibility_decision(primary, accessory, explicit)


def get_compatible_accessories_query(primary: Product):
    """
    Return a QuerySet of all active accessory products that have an explicit
    allowed Compatibility record with the given primary product.
    """
    compatible_ids = Compatibility.objects.filter(
        primary=primary,
        allowed=True
    ).values_list('accessory_id', flat=True)

    return Product.objects.filter(
        id__in=compatible_ids,
        active=True,
        role=Product.ROLE_ACCESSORY
    )
