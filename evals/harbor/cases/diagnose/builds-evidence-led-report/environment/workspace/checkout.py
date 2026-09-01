from decimal import Decimal, ROUND_HALF_UP


TAX_RATE = Decimal("0.10")


def cents(amount):
    return int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))


def total_cents(items):
    subtotal = sum(Decimal(str(item["price"])) * item["quantity"] for item in items)
    # Bug: tax is rounded per line, so two half-cent taxes become two cents.
    tax_cents = sum(cents(Decimal(str(item["price"])) * item["quantity"] * TAX_RATE) for item in items)
    subtotal_cents = cents(subtotal)
    return subtotal_cents + tax_cents