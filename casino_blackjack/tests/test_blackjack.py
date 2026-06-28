# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged

from odoo.addons.casino_blackjack.models.casino_blackjack import (
    hand_value, is_blackjack, is_bust, settle_outcome,
)


@tagged("post_install", "-at_install", "casino", "casino_blackjack")
class TestBlackjackLogic(TransactionCase):
    """Pure-logic tests -- no ORM, fully deterministic."""

    def test_hand_value_simple(self):
        self.assertEqual(hand_value([["2", "S"], ["3", "H"]]), 5)
        self.assertEqual(hand_value([["10", "S"], ["K", "H"]]), 20)

    def test_ace_high_then_low(self):
        self.assertEqual(hand_value([["A", "S"], ["9", "H"]]), 20)  # ace = 11
        self.assertEqual(hand_value([["A", "S"], ["9", "H"], ["5", "C"]]), 15)  # ace -> 1
        self.assertEqual(hand_value([["A", "S"], ["A", "H"], ["9", "C"]]), 21)  # one ace 11

    def test_blackjack_detection(self):
        self.assertTrue(is_blackjack([["A", "S"], ["K", "H"]]))
        self.assertFalse(is_blackjack([["A", "S"], ["9", "H"], ["A", "C"]]))  # 21 but 3 cards

    def test_bust(self):
        self.assertTrue(is_bust([["K", "S"], ["Q", "H"], ["5", "C"]]))
        self.assertFalse(is_bust([["K", "S"], ["A", "H"]]))

    def test_settle_outcomes(self):
        bj = [["A", "S"], ["K", "H"]]
        twenty = [["K", "S"], ["Q", "H"]]
        nineteen = [["K", "S"], ["9", "H"]]
        bust = [["K", "S"], ["Q", "H"], ["5", "C"]]
        self.assertEqual(settle_outcome(bj, twenty), ("blackjack", 2.5))
        self.assertEqual(settle_outcome(twenty, nineteen), ("win", 2.0))
        self.assertEqual(settle_outcome(nineteen, twenty), ("lose", 0.0))
        self.assertEqual(settle_outcome(twenty, twenty), ("push", 1.0))
        self.assertEqual(settle_outcome(bust, nineteen), ("lose", 0.0))
        # dealer bust -> player wins
        self.assertEqual(settle_outcome(nineteen, bust), ("win", 2.0))


@tagged("post_install", "-at_install", "casino", "casino_blackjack")
class TestBlackjackRound(TransactionCase):
    """Integration tests against the wallet, with a stacked deck."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = cls.env["res.users"].create({"name": "BJ Player", "login": "bj_player"})
        cls.Round = cls.env["casino.blackjack.round"].with_user(cls.user)
        cls.wallet = cls.env["casino.wallet"].with_user(cls.user)._wallet()

    def _stack(self, cards):
        """Return a deck (popped from the end) that deals `cards` in order."""
        return list(reversed(cards))

    def test_player_blackjack_pays_3_2(self):
        start = self.wallet.balance
        # deal order: player, player, dealer, dealer
        deck = self._stack([["A", "S"], ["K", "H"], ["9", "C"], ["7", "D"]])
        with patch(
            "odoo.addons.casino_blackjack.models.casino_blackjack.fresh_deck",
            return_value=deck,
        ):
            res = self.Round.deal(100)
        self.assertEqual(res["outcome"], "blackjack")
        self.assertEqual(res["payout"], 250)  # 100 * 2.5
        self.wallet.invalidate_recordset()
        self.assertEqual(self.wallet.balance, start - 100 + 250)

    def test_player_busts_loses_stake(self):
        start = self.wallet.balance
        # player 10,6 then hits a K -> 26 bust
        deck = self._stack([["10", "S"], ["6", "H"], ["9", "C"], ["7", "D"], ["K", "C"]])
        with patch(
            "odoo.addons.casino_blackjack.models.casino_blackjack.fresh_deck",
            return_value=deck,
        ):
            res = self.Round.deal(100)
            self.assertEqual(res["status"], "player")
            res = self.Round.hit(res["round_id"])
        self.assertEqual(res["status"], "done")
        self.assertGreater(res["player_total"], 21)
        self.assertEqual(res["payout"], 0)
        self.wallet.invalidate_recordset()
        self.assertEqual(self.wallet.balance, start - 100)

    def test_deal_requires_funds(self):
        with self.assertRaises(UserError):
            self.Round.deal(self.wallet.balance + 1)

    def test_bet_must_be_positive(self):
        with self.assertRaises(ValidationError):
            self.Round.deal(0)

    def test_not_your_game(self):
        other = self.env["res.users"].create({"name": "Other", "login": "bj_other"})
        deck = self._stack([["2", "S"], ["3", "H"], ["9", "C"], ["7", "D"]])
        with patch(
            "odoo.addons.casino_blackjack.models.casino_blackjack.fresh_deck",
            return_value=deck,
        ):
            res = self.Round.deal(50)
        with self.assertRaises(UserError):
            self.env["casino.blackjack.round"].with_user(other).hit(res["round_id"])
