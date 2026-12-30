"""
CartIQ context processors.

A context processor is a Python function that receives the request and
returns a dictionary. That dictionary is merged into the template context
for EVERY template rendered — no need to pass the data from each view.

Registered in settings.py → TEMPLATES → context_processors.

cart_context:
    Adds 'cart_item_count' to every page so the navbar badge always shows
    the current number of cart items without each view having to fetch it.
"""

from django.conf import settings
from django.core.exceptions import ObjectDoesNotExist


def cart_context(request):
    """
    Inject cart item count and public preview flag into every template context.

    Why try/except?
        request.user.cart may raise RelatedObjectDoesNotExist if the user
        has no cart yet (before their first add-to-cart). We return 0 safely.
    """
    public_preview = bool(getattr(settings, 'CARTIQ_PUBLIC_PREVIEW', False))
    if (not public_preview) and request.user.is_authenticated:
        try:
            count = request.user.cart.item_count
        except ObjectDoesNotExist:
            count = 0
        return {'cart_item_count': count, 'public_preview': False}
    return {'cart_item_count': 0, 'public_preview': public_preview}
