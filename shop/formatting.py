"""
Deterministic Indian Rupee (INR) formatting helpers using exact integer paise
or Decimal arithmetic (never binary float).
"""

from decimal import Decimal, ROUND_HALF_UP


def format_inr_paise(paise: int) -> str:
    """
    Format integer paise using Indian numbering (e.g., 1,50,000 or 49,999.99).
    Whole rupee amounts omit '.00'; non-zero paise are always preserved with 2 digits.
    """
    sign = '-' if paise < 0 else ''
    abs_paise = abs(int(paise))
    rupees, rem_paise = divmod(abs_paise, 100)

    s = str(rupees)
    if len(s) <= 3:
        grouped = s
    else:
        last3 = s[-3:]
        rest = s[:-3]
        chunks = []
        while len(rest) > 2:
            chunks.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            chunks.append(rest)
        grouped = ','.join(reversed(chunks)) + ',' + last3

    if rem_paise:
        return f'{sign}{grouped}.{rem_paise:02d}'
    return f'{sign}{grouped}'


def format_inr_decimal(amount: Decimal) -> str:
    """Convert a Decimal INR amount to exact paise and format using Indian grouping."""
    paise = int((Decimal(amount) * 100).quantize(Decimal('1'), rounding=ROUND_HALF_UP))
    return format_inr_paise(paise)
