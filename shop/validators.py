"""
Server-side upload validators and safe storage path generators for CartIQ.

Enforces FR-16 product image validation:
- Allowed formats strictly from decoded header/pixel stream: JPEG, PNG, WebP.
- Maximum upload size: 2 MB (2,097,152 bytes) for Product uploads (static hero/video assets unaffected).
- Reasonable dimensions: 16x16 to 4096x4096 pixels.
- Decompression bomb guard: maximum 16,000,000 pixels and Pillow warning escalation.
- Safe generated filenames ignoring user-supplied paths and untrusted extensions.
"""

import re
import uuid
import warnings
from io import BytesIO
from django.core.exceptions import ValidationError
from PIL import Image, UnidentifiedImageError

MAX_PRODUCT_IMAGE_BYTES = 2 * 1024 * 1024  # 2 MB
MIN_IMAGE_DIM = 16
MAX_IMAGE_DIM = 4096
MAX_IMAGE_PIXELS = 16_000_000  # 16 MP decompression-bomb ceiling

ALLOWED_PIL_FORMATS = {
    'JPEG': 'jpg',
    'PNG': 'png',
    'WEBP': 'webp',
}

ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp'}


def product_image_upload_path(instance, filename: str) -> str:
    """
    Generate a collision-free, sanitized upload path under media/products/.
    Never preserves arbitrary client directory paths or unvalidated filenames.
    """
    ext = 'jpg'
    if '.' in (filename or ''):
        candidate_ext = '.' + filename.rsplit('.', 1)[-1].lower()
        if candidate_ext in ALLOWED_EXTENSIONS:
            ext = 'jpg' if candidate_ext == '.jpeg' else candidate_ext.lstrip('.')

    raw_sku = getattr(instance, 'sku', '') or 'product'
    safe_sku = re.sub(r'[^a-z0-9_-]', '', str(raw_sku).lower())[:20] or 'product'
    return f'products/{safe_sku}_{uuid.uuid4().hex[:12]}.{ext}'


def validate_product_image_upload(file_obj) -> None:
    """
    Validate an uploaded product image's size, format, dimensions, and actual decoded contents.
    Raises django.core.exceptions.ValidationError on any unsafe, corrupt, or invalid upload.
    """
    if not file_obj:
        return

    file_size = getattr(file_obj, 'size', None)
    if file_size is not None and file_size > MAX_PRODUCT_IMAGE_BYTES:
        mb = MAX_PRODUCT_IMAGE_BYTES / (1024 * 1024)
        raise ValidationError(
            f'Product image exceeds the maximum allowed file size of {mb:.0f} MB.'
        )
    if file_size == 0:
        raise ValidationError('Uploaded product image file is empty.')

    original_name = getattr(file_obj, 'name', '') or ''
    if original_name:
        ext = ('.' + original_name.rsplit('.', 1)[-1].lower()) if '.' in original_name else ''
        if ext not in ALLOWED_EXTENSIONS:
            raise ValidationError(
                'Unsupported image extension. Allowed formats: JPEG (.jpg, .jpeg), PNG (.png), WebP (.webp).'
            )

    pos = file_obj.tell() if hasattr(file_obj, 'tell') else None
    try:
        if hasattr(file_obj, 'seek'):
            file_obj.seek(0)
        raw_bytes = file_obj.read(MAX_PRODUCT_IMAGE_BYTES + 1)
    finally:
        if pos is not None and hasattr(file_obj, 'seek'):
            file_obj.seek(pos)

    if len(raw_bytes) > MAX_PRODUCT_IMAGE_BYTES:
        raise ValidationError('Product image exceeds maximum allowed size of 2 MB.')
    if not raw_bytes:
        raise ValidationError('Uploaded product image contains no data.')

    old_max_pixels = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)

            # Pass 1: Structural & header check
            with Image.open(BytesIO(raw_bytes)) as img:
                fmt = (img.format or '').upper()
                if fmt not in ALLOWED_PIL_FORMATS:
                    raise ValidationError(
                        f'Invalid image format ({fmt or "unknown"}). Only JPEG, PNG, and WebP are permitted.'
                    )
                width, height = img.size
                if width < MIN_IMAGE_DIM or height < MIN_IMAGE_DIM:
                    raise ValidationError(
                        f'Image dimensions ({width}x{height}) are too small; minimum is {MIN_IMAGE_DIM}x{MIN_IMAGE_DIM}px.'
                    )
                if width > MAX_IMAGE_DIM or height > MAX_IMAGE_DIM or (width * height) > MAX_IMAGE_PIXELS:
                    raise ValidationError(
                        f'Image dimensions ({width}x{height}) exceed the {MAX_IMAGE_DIM}px / 16 MP limit.'
                    )
                img.verify()

            # Pass 2: Full pixel decode verification to catch corrupted payloads
            with Image.open(BytesIO(raw_bytes)) as img_decode:
                img_decode.load()

    except (Image.DecompressionBombError, Image.DecompressionBombWarning):
        raise ValidationError(
            'Image rejected by decompression-bomb protection (exceeds safe pixel limits).'
        )
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError) as exc:
        raise ValidationError(f'Uploaded file is not a valid readable JPEG, PNG, or WebP image ({exc}).')
    finally:
        Image.MAX_IMAGE_PIXELS = old_max_pixels
        if hasattr(file_obj, 'seek'):
            file_obj.seek(0)
