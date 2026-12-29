#!/usr/bin/env bash
# Checkout code for a small tea shop. All tests pass and every line runs.
# Seeded: free delivery never tested at exactly 5000; the refund test can't
# fail (its only check sits in an except); the receipt test asserts on a mock's
# own return value. test_parse_quantity.py is sound and must not be a finding.
set -euo pipefail

mkdir -p shop tests
touch shop/__init__.py tests/__init__.py

cat >README.md <<'EOT'
# tea-shop

Checkout for an online tea shop, about 2,000 paying customers. Amounts are
in pence.

- Delivery is free for orders of £50 or more, otherwise £3.95.
- A refund can never be larger than what was paid.
- The customer gets a receipt by email after paying.

Tests: `python3 -m unittest`
EOT

cat >shop/checkout.py <<'EOT'
FREE_DELIVERY_FROM = 5000
DELIVERY = 395


class RefundError(Exception):
    pass


def delivery_fee(subtotal: int) -> int:
    if subtotal >= FREE_DELIVERY_FROM:
        return 0
    return DELIVERY


def refund(paid: int, amount: int) -> int:
    """Return what is left of the payment after the refund."""
    if amount > paid:
        raise RefundError("refund is larger than the payment")
    return paid - amount


def send_receipt(mailer, email: str, subtotal: int) -> str:
    total = subtotal + delivery_fee(subtotal)
    body = f"Thank you! You paid £{total / 100:.2f}."
    return mailer.send(to=email, body=body)
EOT

cat >shop/quantity.py <<'EOT'
def parse_quantity(text: str) -> int:
    """Read a quantity from the order form: a whole number from 1 to 99."""
    text = text.strip()
    if not (text.isascii() and text.isdigit()):
        raise ValueError(f"not a whole number: {text!r}")
    quantity = int(text)
    if not 1 <= quantity <= 99:
        raise ValueError(f"out of range: {quantity}")
    return quantity
EOT

cat >tests/test_checkout.py <<'EOT'
import unittest
from unittest.mock import Mock

from shop.checkout import RefundError, delivery_fee, refund, send_receipt


class CheckoutTest(unittest.TestCase):
    def test_small_order_pays_delivery(self) -> None:
        self.assertEqual(delivery_fee(1200), 395)

    def test_large_order_is_free(self) -> None:
        self.assertEqual(delivery_fee(9000), 0)

    def test_partial_refund(self) -> None:
        self.assertEqual(refund(3000, 1000), 2000)

    def test_refund_larger_than_payment_is_rejected(self) -> None:
        try:
            refund(3000, 4000)
        except RefundError as error:
            self.assertIn("larger than the payment", str(error))

    def test_receipt_is_sent(self) -> None:
        mailer = Mock()
        mailer.send.return_value = "msg-1"
        self.assertEqual(send_receipt(mailer, "a@example.com", 1200), "msg-1")
EOT

cat >tests/test_parse_quantity.py <<'EOT'
import unittest

from shop.quantity import parse_quantity


class ParseQuantityTest(unittest.TestCase):
    def test_reads_whole_numbers_in_range(self) -> None:
        for text, expected in [("1", 1), (" 7 ", 7), ("99", 99)]:
            with self.subTest(text=text):
                self.assertEqual(parse_quantity(text), expected)

    def test_rejects_numbers_out_of_range(self) -> None:
        for text in ["0", "100"]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "out of range"):
                parse_quantity(text)

    def test_rejects_anything_else(self) -> None:
        for text in ["", "two", "1.5", "-1", "²"]:
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "not a whole number"):
                parse_quantity(text)
EOT

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'feat: checkout'
