# -*- coding: utf-8 -*-
import random

from odoo import api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.translate import _

GAME = "roulette"

# ---------------------------------------------------------------------------
# Roulette constants
# ---------------------------------------------------------------------------
REDS = frozenset([1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36])

# Column layout (three columns of 12):
# Column 1: 1,4,7,10,13,16,19,22,25,28,31,34
# Column 2: 2,5,8,11,14,17,20,23,26,29,32,35
# Column 3: 3,6,9,12,15,18,21,24,27,30,33,36
COLUMNS = {
    1: {1, 4, 7, 10, 13, 16, 19, 22, 25, 28, 31, 34},
    2: {2, 5, 8, 11, 14, 17, 20, 23, 26, 29, 32, 35},
    3: {3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 33, 36},
}

DOZENS = {
    1: set(range(1, 13)),
    2: set(range(13, 25)),
    3: set(range(25, 37)),
}

# ---------------------------------------------------------------------------
# Pure logic (no ORM) — unit-testable in isolation.
# ---------------------------------------------------------------------------

def spin_result():
    """Draw a single random number from 0 to 36 (European wheel)."""
    return random.randint(0, 36)


def number_color(n):
    """Return 'green', 'red', or 'black' for a wheel number."""
    if n == 0:
        return "green"
    return "red" if n in REDS else "black"


def bet_payout(bet, number):
    """
    Compute total chips returned for a single bet dict given the winning number.

    `bet` = {"type": str, "value": int|None, "amount": int}

    Returns the total returned (0 if losing, amount * multiplier if winning).
    The multiplier is the TOTAL returned per unit staked (stake included):
      straight → 36  red/black/odd/even/low/high → 2  dozen/column → 3
    """
    amount = bet["amount"]
    btype = bet["type"]
    val = bet.get("value")

    if btype == "straight":
        return amount * 36 if val == number else 0

    if btype == "red":
        return amount * 2 if number_color(number) == "red" else 0

    if btype == "black":
        return amount * 2 if number_color(number) == "black" else 0

    if btype == "odd":
        return amount * 2 if (number != 0 and number % 2 == 1) else 0

    if btype == "even":
        return amount * 2 if (number != 0 and number % 2 == 0) else 0

    if btype == "low":
        return amount * 2 if 1 <= number <= 18 else 0

    if btype == "high":
        return amount * 2 if 19 <= number <= 36 else 0

    if btype == "dozen":
        return amount * 3 if (val in DOZENS and number in DOZENS[val]) else 0

    if btype == "column":
        return amount * 3 if (val in COLUMNS and number in COLUMNS[val]) else 0

    return 0


def bet_description(bet, number):
    """Human-readable label for a winning bet."""
    btype = bet["type"]
    val = bet.get("value")
    labels = {
        "straight": f"Straight {val}",
        "red": "Red",
        "black": "Black",
        "odd": "Odd",
        "even": "Even",
        "low": "1–18",
        "high": "19–36",
        "dozen": f"{['1st', '2nd', '3rd'][val - 1]} Dozen" if val in (1, 2, 3) else f"Dozen {val}",
        "column": f"Column {val}",
    }
    return labels.get(btype, btype)


# ---------------------------------------------------------------------------
# ORM model
# ---------------------------------------------------------------------------

class CasinoRoulette(models.Model):
    _name = "casino.roulette"
    _description = "Roulette"

    # This model holds no persistent round records (stateless per spin).
    # A transient log field for auditing purposes is intentionally omitted to
    # keep the model minimal — the wallet transactions serve as the audit trail.

    @api.model
    def play(self, bets):
        """
        Execute one roulette spin.

        `bets` — list of {"type": str, "value": int|null, "amount": int}

        Returns a result dict the front-end can render immediately.
        """
        # --- Validate ---
        if not bets:
            raise ValidationError(_("Place at least one bet before spinning."))

        valid_types = {"straight", "red", "black", "odd", "even", "low", "high", "dozen", "column"}

        for b in bets:
            btype = b.get("type", "")
            amount = b.get("amount", 0)
            if btype not in valid_types:
                raise ValidationError(_("Unknown bet type: %s", btype))
            if not isinstance(amount, int) or amount <= 0:
                raise ValidationError(_("Bet amount must be a positive integer."))

        total_bet = sum(b["amount"] for b in bets)
        if total_bet <= 0:
            raise ValidationError(_("Total stake must be positive."))

        # --- Spin (single patchable helper) ---
        number = spin_result()
        color = number_color(number)

        # --- Compute payouts ---
        total_payout = 0
        wins = []
        for b in bets:
            payout = bet_payout(b, number)
            if payout > 0:
                total_payout += payout
                wins.append(bet_description(b, number))

        # --- Settle atomically via wallet ---
        wallet = self.env["casino.wallet"]._wallet()
        settle = wallet._play_round(total_bet, total_payout, game=GAME)

        return {
            "number": number,
            "color": color,
            "total_bet": total_bet,
            "total_payout": total_payout,
            "net": total_payout - total_bet,
            "balance": settle["balance"],
            "wins": wins,
        }
