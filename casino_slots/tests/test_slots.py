# -*- coding: utf-8 -*-
"""
Unit tests for casino_slots.

Patch point:
    odoo.addons.casino_slots.models.casino_slots.spin_grid

The patched function must accept no arguments and return a 3×5 grid
(list of 3 rows, each a list of 5 symbol strings).
"""
from unittest.mock import patch

from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged

from odoo.addons.casino_slots.models.casino_slots import (
    PAYLINES,
    PAYTABLE,
    NUM_LINES,
    evaluate_line,
    compute_payout,
)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _grid(rows):
    """Accept a list of 3 strings (each 5 chars / symbols separated by spaces)
    or a raw list[3][5]; normalise to list[3][list[5]]."""
    return rows  # already list[3][list[5]]


def _fixed_grid(symbol, noise="🍒"):
    """Return a 3×5 grid where every cell contains `symbol`."""
    return [[symbol] * 5 for _ in range(3)]


def _patch_spin(grid):
    """Context-manager: replace spin_grid() to return `grid`."""
    return patch(
        "odoo.addons.casino_slots.models.casino_slots.spin_grid",
        return_value=grid,
    )


# ---------------------------------------------------------------------------
# Pure-logic tests (no ORM)
# ---------------------------------------------------------------------------

@tagged("post_install", "-at_install", "casino", "casino_slots")
class TestSlotsLogic(TransactionCase):
    """Deterministic tests of the line-evaluation and payout math."""

    # ── evaluate_line ──────────────────────────────────────────────────

    def test_evaluate_line_3_match(self):
        # top row: first 3 cols are 🍒, rest noise
        grid = [
            ["🍒", "🍒", "🍒", "🍋", "🔔"],
            ["🍋", "🍋", "🍋", "🍋", "🍋"],
            ["🔔", "🔔", "🔔", "🔔", "🔔"],
        ]
        sym, length = evaluate_line(grid, PAYLINES[0])  # top row
        self.assertEqual(sym, "🍒")
        self.assertEqual(length, 3)

    def test_evaluate_line_5_match(self):
        grid = _fixed_grid("⭐")
        sym, length = evaluate_line(grid, PAYLINES[1])  # middle row
        self.assertEqual(sym, "⭐")
        self.assertEqual(length, 5)

    def test_evaluate_line_no_match(self):
        # first two cells match but third differs → no win
        grid = [
            ["🍒", "🍒", "🍋", "🍒", "🍒"],
            ["🍋"] * 5,
            ["🔔"] * 5,
        ]
        sym, length = evaluate_line(grid, PAYLINES[0])  # top row
        self.assertIsNone(sym)
        self.assertEqual(length, 0)

    def test_evaluate_diagonal_v_shape(self):
        # V-shape payline: (0,0),(1,1),(2,2),(1,3),(0,4)
        # all 5 cells = 💎  → 5-of-a-kind win
        grid = [
            ["💎", "🍒", "🍒", "🍒", "💎"],
            ["🍒", "💎", "🍒", "💎", "🍒"],
            ["🍒", "🍒", "💎", "🍒", "🍒"],
        ]
        sym, length = evaluate_line(grid, PAYLINES[3])  # V-shape
        self.assertEqual(sym, "💎")
        self.assertEqual(length, 5)

    # ── compute_payout ──────────────────────────────────────────────────

    def test_no_win_grid_pays_zero(self):
        # All different on every row → impossible to have 3 consecutive same
        grid = [
            ["🍒", "🍋", "🍒", "🍋", "🍒"],
            ["🍒", "🍋", "🍒", "🍋", "🍒"],
            ["🍒", "🍋", "🍒", "🍋", "🍒"],
        ]
        payout, lines = compute_payout(grid, line_bet=10)
        self.assertEqual(payout, 0)
        self.assertEqual(lines, [])

    def test_three_of_a_kind_cherry_pays_correctly(self):
        # Middle row: 🍒 🍒 🍒 _ _  (3-of-a-kind Cherry, multiplier=2)
        grid = [
            ["🍋", "🍋", "🍋", "🍋", "🍋"],
            ["🍒", "🍒", "🍒", "🍋", "🍋"],
            ["🍋", "🍋", "🍋", "🍋", "🍋"],
        ]
        line_bet = 10
        payout, lines = compute_payout(grid, line_bet=line_bet)
        # Middle row wins with 3 cherries; top and bottom rows have 5-of-a-kind Lemon (mult=15)
        # We only care about Cherry 3-match contribution:
        cherry_lines = [l for l in lines if l["symbol"] == "🍒"]
        self.assertEqual(len(cherry_lines), 1)
        self.assertEqual(cherry_lines[0]["count"], 3)
        expected_mult = PAYTABLE["🍒"][3]  # 2
        self.assertEqual(cherry_lines[0]["payout"], line_bet * expected_mult)

    def test_five_of_a_kind_seven_pays_jackpot(self):
        # All sevens → every payline wins 5-of-a-kind
        grid = _fixed_grid("7️⃣")
        line_bet = 10
        payout, lines = compute_payout(grid, line_bet=line_bet)
        jackpot_mult = PAYTABLE["7️⃣"][5]  # 200
        expected_per_line = line_bet * jackpot_mult
        # All 5 paylines should win
        self.assertEqual(len(lines), 5)
        for l in lines:
            self.assertEqual(l["payout"], expected_per_line)
        self.assertEqual(payout, expected_per_line * 5)

    def test_four_of_a_kind_star(self):
        # top row: ⭐ ⭐ ⭐ ⭐ 🍒  → 4-of-a-kind Star (mult=15)
        grid = [
            ["⭐", "⭐", "⭐", "⭐", "🍒"],
            ["🍋", "🍋", "🍋", "🍋", "🍋"],
            ["🔔", "🔔", "🔔", "🔔", "🔔"],
        ]
        line_bet = 20
        payout, lines = compute_payout(grid, line_bet=line_bet)
        star_lines = [l for l in lines if l["symbol"] == "⭐"]
        self.assertEqual(len(star_lines), 1)
        self.assertEqual(star_lines[0]["count"], 4)
        self.assertEqual(star_lines[0]["payout"], line_bet * PAYTABLE["⭐"][4])

    # ── paytable consistency ──────────────────────────────────────────────

    def test_paytable_higher_count_higher_mult(self):
        for sym, table in PAYTABLE.items():
            counts = sorted(table.keys())
            for i in range(len(counts) - 1):
                self.assertLess(
                    table[counts[i]], table[counts[i + 1]],
                    f"Paytable for {sym}: mult({counts[i]}) should be < mult({counts[i+1]})",
                )


# ---------------------------------------------------------------------------
# Integration tests (with ORM and wallet)
# ---------------------------------------------------------------------------

@tagged("post_install", "-at_install", "casino", "casino_slots")
class TestSlotsRound(TransactionCase):
    """Integration tests against the wallet, with spin_grid patched."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = cls.env["res.users"].create(
            {"name": "Slots Player", "login": "slots_player"}
        )
        cls.Slots = cls.env["casino.slots"].with_user(cls.user)
        cls.wallet_env = cls.env["casino.wallet"].with_user(cls.user)

    def _wallet(self):
        w = self.wallet_env._wallet()
        w.invalidate_recordset()
        return w

    # ── Wins and losses ───────────────────────────────────────────────────

    def test_full_loss_debits_bet(self):
        """A losing grid debits exactly `bet` chips and returns 0 payout."""
        no_win_grid = [
            ["🍒", "🍋", "🍒", "🍋", "🍒"],
            ["🍒", "🍋", "🍒", "🍋", "🍒"],
            ["🍒", "🍋", "🍒", "🍋", "🍒"],
        ]
        start = self._wallet().balance
        with _patch_spin(no_win_grid):
            r = self.Slots.play(NUM_LINES * 10)  # bet=50, line_bet=10

        self.assertEqual(r["payout"], 0)
        self.assertEqual(r["net"], -(NUM_LINES * 10))
        self.assertEqual(r["balance"], start - NUM_LINES * 10)

    def test_win_credits_correct_payout(self):
        """A jackpot grid (all sevens) pays exactly the expected amount."""
        jackpot_grid = _fixed_grid("7️⃣")
        line_bet = 10
        bet = line_bet * NUM_LINES  # 50
        # Expected: 5 lines × line_bet × mult(200) = 5 × 10 × 200 = 10000
        expected_payout = NUM_LINES * line_bet * PAYTABLE["7️⃣"][5]
        start = self._wallet().balance
        with _patch_spin(jackpot_grid):
            r = self.Slots.play(bet)

        self.assertEqual(r["payout"], expected_payout)
        self.assertEqual(r["net"], expected_payout - bet)
        self.assertEqual(r["balance"], start - bet + expected_payout)
        self.assertEqual(len(r["lines"]), 5)

    def test_grid_returned_matches_patch(self):
        """The grid in the response is exactly what spin_grid returned."""
        fixed = _fixed_grid("🔔")
        with _patch_spin(fixed):
            r = self.Slots.play(NUM_LINES)

        self.assertEqual(r["grid"], fixed)

    # ── Validation errors ─────────────────────────────────────────────────

    def test_bet_zero_raises_validation_error(self):
        with self.assertRaises(ValidationError):
            self.Slots.play(0)

    def test_bet_negative_raises_validation_error(self):
        with self.assertRaises(ValidationError):
            self.Slots.play(-10)

    def test_insufficient_funds_raises_user_error(self):
        wallet = self._wallet()
        with self.assertRaises(UserError):
            self.Slots.play(wallet.balance + 1)

    # ── Bet semantics ─────────────────────────────────────────────────────

    def test_line_bet_integer_division(self):
        """bet=7 with NUM_LINES=5 → line_bet=1 (7//5).
        A 3-of-a-kind Cherry on middle row should pay 1 * 2 = 2."""
        grid = [
            ["🍋", "🍋", "🍋", "🍋", "🍋"],
            ["🍒", "🍒", "🍒", "🍋", "🍋"],
            ["🍋", "🍋", "🍋", "🍋", "🍋"],
        ]
        with _patch_spin(grid):
            r = self.Slots.play(7)  # line_bet = 7 // 5 = 1

        cherry_lines = [l for l in r["lines"] if l["symbol"] == "🍒"]
        self.assertEqual(len(cherry_lines), 1)
        self.assertEqual(cherry_lines[0]["payout"], 1 * PAYTABLE["🍒"][3])
