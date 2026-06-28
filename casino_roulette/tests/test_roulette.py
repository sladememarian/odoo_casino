# -*- coding: utf-8 -*-
from unittest.mock import patch

from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged

from odoo.addons.casino_roulette.models.casino_roulette import (
    number_color,
    bet_payout,
    spin_result,
    REDS,
)


@tagged("post_install", "-at_install", "casino", "casino_roulette")
class TestRouletteLogic(TransactionCase):
    """Pure-logic tests — no ORM, fully deterministic."""

    # --- Color mapping ---

    def test_zero_is_green(self):
        self.assertEqual(number_color(0), "green")

    def test_known_reds(self):
        for n in [1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36]:
            with self.subTest(n=n):
                self.assertEqual(number_color(n), "red")

    def test_known_blacks(self):
        # All non-zero numbers not in REDS should be black
        blacks = [n for n in range(1, 37) if n not in REDS]
        for n in blacks:
            with self.subTest(n=n):
                self.assertEqual(number_color(n), "black")

    # --- Bet payout logic ---

    def test_straight_win(self):
        bet = {"type": "straight", "value": 17, "amount": 10}
        self.assertEqual(bet_payout(bet, 17), 360)   # 10 * 36

    def test_straight_lose(self):
        bet = {"type": "straight", "value": 17, "amount": 10}
        self.assertEqual(bet_payout(bet, 18), 0)

    def test_straight_zero(self):
        bet = {"type": "straight", "value": 0, "amount": 25}
        self.assertEqual(bet_payout(bet, 0), 900)    # 25 * 36

    def test_red_win(self):
        bet = {"type": "red", "value": None, "amount": 50}
        # 1 is red
        self.assertEqual(bet_payout(bet, 1), 100)

    def test_red_lose_on_black(self):
        bet = {"type": "red", "value": None, "amount": 50}
        # 2 is black
        self.assertEqual(bet_payout(bet, 2), 0)

    def test_red_lose_on_zero(self):
        bet = {"type": "red", "value": None, "amount": 50}
        self.assertEqual(bet_payout(bet, 0), 0)

    def test_black_win(self):
        bet = {"type": "black", "value": None, "amount": 50}
        # 2 is black
        self.assertEqual(bet_payout(bet, 2), 100)

    def test_odd_win(self):
        bet = {"type": "odd", "value": None, "amount": 20}
        self.assertEqual(bet_payout(bet, 7), 40)

    def test_odd_lose_on_even(self):
        bet = {"type": "odd", "value": None, "amount": 20}
        self.assertEqual(bet_payout(bet, 8), 0)

    def test_odd_lose_on_zero(self):
        bet = {"type": "odd", "value": None, "amount": 20}
        self.assertEqual(bet_payout(bet, 0), 0)

    def test_even_win(self):
        bet = {"type": "even", "value": None, "amount": 20}
        self.assertEqual(bet_payout(bet, 8), 40)

    def test_even_lose_on_zero(self):
        bet = {"type": "even", "value": None, "amount": 20}
        self.assertEqual(bet_payout(bet, 0), 0)

    def test_low_win(self):
        bet = {"type": "low", "value": None, "amount": 30}
        self.assertEqual(bet_payout(bet, 1), 60)
        self.assertEqual(bet_payout(bet, 18), 60)

    def test_low_lose(self):
        bet = {"type": "low", "value": None, "amount": 30}
        self.assertEqual(bet_payout(bet, 19), 0)
        self.assertEqual(bet_payout(bet, 0), 0)

    def test_high_win(self):
        bet = {"type": "high", "value": None, "amount": 30}
        self.assertEqual(bet_payout(bet, 19), 60)
        self.assertEqual(bet_payout(bet, 36), 60)

    def test_high_lose(self):
        bet = {"type": "high", "value": None, "amount": 30}
        self.assertEqual(bet_payout(bet, 18), 0)
        self.assertEqual(bet_payout(bet, 0), 0)

    def test_dozen_1_win(self):
        bet = {"type": "dozen", "value": 1, "amount": 10}
        for n in range(1, 13):
            with self.subTest(n=n):
                self.assertEqual(bet_payout(bet, n), 30)

    def test_dozen_1_lose(self):
        bet = {"type": "dozen", "value": 1, "amount": 10}
        self.assertEqual(bet_payout(bet, 13), 0)
        self.assertEqual(bet_payout(bet, 0), 0)

    def test_dozen_2_win(self):
        bet = {"type": "dozen", "value": 2, "amount": 10}
        for n in range(13, 25):
            with self.subTest(n=n):
                self.assertEqual(bet_payout(bet, n), 30)

    def test_dozen_3_win(self):
        bet = {"type": "dozen", "value": 3, "amount": 10}
        for n in range(25, 37):
            with self.subTest(n=n):
                self.assertEqual(bet_payout(bet, n), 30)

    def test_column_1_win(self):
        bet = {"type": "column", "value": 1, "amount": 10}
        for n in [1, 4, 7, 10, 13, 16, 19, 22, 25, 28, 31, 34]:
            with self.subTest(n=n):
                self.assertEqual(bet_payout(bet, n), 30)

    def test_column_2_win(self):
        bet = {"type": "column", "value": 2, "amount": 10}
        for n in [2, 5, 8, 11, 14, 17, 20, 23, 26, 29, 32, 35]:
            with self.subTest(n=n):
                self.assertEqual(bet_payout(bet, n), 30)

    def test_column_3_win(self):
        bet = {"type": "column", "value": 3, "amount": 10}
        for n in [3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 33, 36]:
            with self.subTest(n=n):
                self.assertEqual(bet_payout(bet, n), 30)

    def test_column_lose_on_zero(self):
        bet = {"type": "column", "value": 1, "amount": 10}
        self.assertEqual(bet_payout(bet, 0), 0)

    def test_unknown_bet_type_returns_zero(self):
        bet = {"type": "martingale", "value": None, "amount": 10}
        self.assertEqual(bet_payout(bet, 5), 0)


@tagged("post_install", "-at_install", "casino", "casino_roulette")
class TestRoulettePlay(TransactionCase):
    """Integration tests against the wallet, with patched spin_result."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = cls.env["res.users"].create({
            "name": "Roulette Player",
            "login": "roulette_player",
        })
        cls.Roulette = cls.env["casino.roulette"].with_user(cls.user)
        cls.wallet = cls.env["casino.wallet"].with_user(cls.user)._wallet()

    def _patch_spin(self, number):
        """Context manager: make spin_result() return a fixed number."""
        return patch(
            "odoo.addons.casino_roulette.models.casino_roulette.spin_result",
            return_value=number,
        )

    def test_straight_bet_win_debits_and_credits(self):
        start = self.wallet.balance
        with self._patch_spin(17):
            result = self.Roulette.play([
                {"type": "straight", "value": 17, "amount": 10},
            ])
        self.assertEqual(result["number"], 17)
        self.assertEqual(result["color"], "black")  # 17 is black on a European wheel
        self.assertEqual(result["total_bet"], 10)
        self.assertEqual(result["total_payout"], 360)  # 10 * 36
        self.assertEqual(result["net"], 350)
        self.wallet.invalidate_recordset()
        self.assertEqual(self.wallet.balance, start - 10 + 360)

    def test_straight_bet_lose(self):
        start = self.wallet.balance
        with self._patch_spin(5):
            result = self.Roulette.play([
                {"type": "straight", "value": 17, "amount": 50},
            ])
        self.assertEqual(result["number"], 5)
        self.assertEqual(result["total_payout"], 0)
        self.assertEqual(result["net"], -50)
        self.wallet.invalidate_recordset()
        self.assertEqual(self.wallet.balance, start - 50)

    def test_red_bet_win(self):
        # 1 is red
        with self._patch_spin(1):
            result = self.Roulette.play([
                {"type": "red", "value": None, "amount": 100},
            ])
        self.assertEqual(result["total_payout"], 200)
        self.assertIn("Red", result["wins"])

    def test_multiple_bets_win(self):
        start = self.wallet.balance
        # Spin lands on 19 (red AND odd): straight 19 wins (360), red wins (200), odd wins (200)
        with self._patch_spin(19):
            result = self.Roulette.play([
                {"type": "straight", "value": 19, "amount": 10},
                {"type": "red",      "value": None, "amount": 100},
                {"type": "odd",      "value": None, "amount": 100},
            ])
        self.assertEqual(result["total_bet"], 210)
        self.assertEqual(result["total_payout"], 10 * 36 + 100 * 2 + 100 * 2)
        self.wallet.invalidate_recordset()
        self.assertEqual(self.wallet.balance, start - 210 + result["total_payout"])

    def test_zero_loses_all_even_money(self):
        with self._patch_spin(0):
            result = self.Roulette.play([
                {"type": "red",  "value": None, "amount": 50},
                {"type": "odd",  "value": None, "amount": 50},
                {"type": "low",  "value": None, "amount": 50},
            ])
        self.assertEqual(result["number"], 0)
        self.assertEqual(result["color"], "green")
        self.assertEqual(result["total_payout"], 0)
        self.assertEqual(len(result["wins"]), 0)

    def test_insufficient_funds_raises(self):
        balance = self.wallet.balance
        with self.assertRaises(UserError):
            with self._patch_spin(1):
                self.Roulette.play([
                    {"type": "straight", "value": 1, "amount": balance + 1},
                ])

    def test_zero_amount_raises(self):
        with self.assertRaises(ValidationError):
            self.Roulette.play([
                {"type": "red", "value": None, "amount": 0},
            ])

    def test_negative_amount_raises(self):
        with self.assertRaises(ValidationError):
            self.Roulette.play([
                {"type": "red", "value": None, "amount": -10},
            ])

    def test_empty_bets_raises(self):
        with self.assertRaises(ValidationError):
            self.Roulette.play([])

    def test_unknown_bet_type_raises(self):
        with self.assertRaises(ValidationError):
            self.Roulette.play([
                {"type": "mystery", "value": None, "amount": 10},
            ])

    def test_result_has_correct_keys(self):
        with self._patch_spin(7):
            result = self.Roulette.play([
                {"type": "black", "value": None, "amount": 25},
            ])
        for key in ("number", "color", "total_bet", "total_payout", "net", "balance", "wins"):
            with self.subTest(key=key):
                self.assertIn(key, result)

    def test_column_win(self):
        # 34 is in column 1 (1,4,7,...,34)
        with self._patch_spin(34):
            result = self.Roulette.play([
                {"type": "column", "value": 1, "amount": 10},
            ])
        self.assertEqual(result["total_payout"], 30)

    def test_dozen_win(self):
        # 24 is in dozen 2 (13-24)
        with self._patch_spin(24):
            result = self.Roulette.play([
                {"type": "dozen", "value": 2, "amount": 10},
            ])
        self.assertEqual(result["total_payout"], 30)
