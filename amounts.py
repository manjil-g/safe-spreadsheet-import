"""Read amounts of money as whole pence, so nothing is ever rounded."""
import re
from decimal import Decimal

LARGEST = 12  # Digits before the decimal point.
AMOUNT = re.compile(r"(?P<sign>-\s*£|£\s*-|-|£|)\s*(?P<pounds>\d{1,3}(?:,\d{3})+|\d+)(?:\.(?P<pence>\d+))?", re.ASCII)


def read_amount(cell):
    """Turn a cell into pence, or say why it can't be done."""
    text = as_text(cell)
    if not text:
        raise ValueError("there’s no amount.")
    shown = f"“{text if len(text) <= 30 else text[:30] + '…'}”"

    # Accountants write minus 300 as (300).
    brackets = re.fullmatch(r"\((.*)\)", text)
    match = AMOUNT.fullmatch(brackets[1] if brackets else text)
    if not match or (brackets and "-" in match["sign"]):
        raise ValueError(f"{shown} isn’t an amount I can be sure of.")

    pounds, pence = match["pounds"].replace(",", ""), match["pence"] or ""
    if len(pence) > 2:
        raise ValueError(f"{shown} has more than two decimal places.")
    if len(pounds) > LARGEST:
        raise ValueError(f"{shown} is too large.")
    total = int(pounds + pence.ljust(2, "0"))
    return -total if brackets or "-" in match["sign"] else total


def as_text(cell):
    if cell is None:
        return ""
    if isinstance(cell, float):
        # Excel stores 0.1 + 0.2 as 0.30000000000000004 but keeps to 15 digits, so do the same.
        return format(Decimal(f"{cell:.15g}"), "f")
    return str(cell).strip().replace("−", "-")


def pounds(pence):
    whole, part = divmod(abs(pence), 100)
    return f"{'-' if pence < 0 else ''}£{whole:,}.{part:02}"
