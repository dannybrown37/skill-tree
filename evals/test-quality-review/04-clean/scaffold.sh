#!/usr/bin/env bash
# A small, well-tested module: limits tested on both sides, exact values, the
# error path, and an in-memory fake with real behaviour. Nothing to fix.
set -euo pipefail

cat >README.md <<'EOT'
# stamps

A loyalty card for one cafe. Every coffee adds a stamp. Ten stamps buy a free
coffee, which uses them up. Cards are created at the till; an unknown card is
an error. One till, one process.

Tests: `python3 -m unittest`
EOT

cat >stamps.py <<'EOT'
from typing import Protocol

STAMPS_FOR_FREE_COFFEE = 10


class UnknownCard(Exception):
    pass


class NotEnoughStamps(Exception):
    pass


class Cards(Protocol):
    def get(self, card: str) -> int | None: ...
    def put(self, card: str, stamps: int) -> None: ...


def add_stamp(cards: Cards, card: str) -> int:
    stamps = _stamps(cards, card) + 1
    cards.put(card, stamps)
    return stamps


def redeem(cards: Cards, card: str) -> int:
    stamps = _stamps(cards, card)
    if stamps < STAMPS_FOR_FREE_COFFEE:
        raise NotEnoughStamps(f"{stamps} of {STAMPS_FOR_FREE_COFFEE} stamps")
    left = stamps - STAMPS_FOR_FREE_COFFEE
    cards.put(card, left)
    return left


def _stamps(cards: Cards, card: str) -> int:
    stamps = cards.get(card)
    if stamps is None:
        raise UnknownCard(card)
    return stamps
EOT

cat >test_stamps.py <<'EOT'
import unittest

from stamps import NotEnoughStamps, UnknownCard, add_stamp, redeem


class FakeCards:
    def __init__(self, **cards: int) -> None:
        self.cards = dict(cards)

    def get(self, card: str) -> int | None:
        return self.cards.get(card)

    def put(self, card: str, stamps: int) -> None:
        self.cards[card] = stamps


class AddStampTest(unittest.TestCase):
    def test_first_stamp_on_a_new_card(self) -> None:
        cards = FakeCards(ana=0)
        self.assertEqual(add_stamp(cards, "ana"), 1)
        self.assertEqual(cards.cards, {"ana": 1})

    def test_adds_to_one_card_only(self) -> None:
        cards = FakeCards(ana=4, ben=7)
        self.assertEqual(add_stamp(cards, "ana"), 5)
        self.assertEqual(cards.cards, {"ana": 5, "ben": 7})

    def test_unknown_card_is_an_error_and_is_not_created(self) -> None:
        cards = FakeCards(ana=4)
        with self.assertRaisesRegex(UnknownCard, "zoe"):
            add_stamp(cards, "zoe")
        self.assertEqual(cards.cards, {"ana": 4})


class RedeemTest(unittest.TestCase):
    def test_exactly_ten_stamps_buys_a_coffee(self) -> None:
        cards = FakeCards(ana=10, ben=10)
        self.assertEqual(redeem(cards, "ana"), 0)
        self.assertEqual(cards.cards, {"ana": 0, "ben": 10})

    def test_extra_stamps_are_kept(self) -> None:
        cards = FakeCards(ana=23)
        self.assertEqual(redeem(cards, "ana"), 13)
        self.assertEqual(cards.cards, {"ana": 13})

    def test_nine_stamps_is_not_enough_and_keeps_them(self) -> None:
        cards = FakeCards(ana=9)
        with self.assertRaisesRegex(NotEnoughStamps, "9 of 10 stamps"):
            redeem(cards, "ana")
        self.assertEqual(cards.cards, {"ana": 9})

    def test_unknown_card_is_an_error_and_is_not_created(self) -> None:
        cards = FakeCards(ana=10)
        with self.assertRaisesRegex(UnknownCard, "zoe"):
            redeem(cards, "zoe")
        self.assertEqual(cards.cards, {"ana": 10})
EOT

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'feat: stamps'
