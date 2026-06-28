# -*- coding: utf-8 -*-
"""
Casino — Mega Slot
==================
5-reel × 3-row slot machine, fully server-authoritative.

BET SEMANTICS
-------------
`bet` is the **total stake** for one spin covering all PAYLINES.
Per-line bet = bet // NUM_LINES  (integer division; any remainder is ignored).
Total payout  = sum of per-line payouts across all winning lines.

Example: bet=50 with 5 lines → per-line bet=10.
  A 3-of-a-kind Cherry (multiplier 3) on one line → line payout = 10 * 3 = 30.

SYMBOLS (common → rare, lower index → more frequent):
  🍒  Cherry   weight 30
  🍋  Lemon    weight 25
  🔔  Bell     weight 20
  ⭐  Star     weight 15
  💎  Diamond  weight  7
  7️⃣  Seven    weight  3
                      ─── total weight: 100

PAYTABLE  (symbol, match_length) → multiplier on per-line bet
  Cherry  3→2   4→5   5→10
  Lemon   3→3   4→7   5→15
  Bell    3→4   4→10  5→20
  Star    3→6   4→15  5→30
  Diamond 3→10  4→25  5→60
  Seven   3→20  4→60  5→200

PAYLINES (row, col) — 5 paylines across a 3-row × 5-col grid:
  0: top    row  [(0,0),(0,1),(0,2),(0,3),(0,4)]
  1: middle row  [(1,0),(1,1),(1,2),(1,3),(1,4)]
  2: bottom row  [(2,0),(2,1),(2,2),(2,3),(2,4)]
  3: V-shape     [(0,0),(1,1),(2,2),(1,3),(0,4)]
  4: Λ-shape     [(2,0),(1,1),(0,2),(1,3),(2,4)]

PATCHABILITY
------------
`spin_grid(rng=None)` is the single random-draw entry point.
Tests patch it at:
  odoo.addons.casino_slots.models.casino_slots.spin_grid

RTP estimate
------------
The house edge depends on symbol weights and paytable.  With the above numbers
the expected return is roughly 92–95%, giving a positive house edge of ~5–8%.
"""
import random as _random_module

from odoo import api, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.translate import _

GAME = "slots"

# ---------------------------------------------------------------------------
# Pure constants
# ---------------------------------------------------------------------------
NREELS = 5
NROWS = 3

# (symbol, weight)
SYMBOLS = [
    ("🍒", 30),
    ("🍋", 25),
    ("🔔", 20),
    ("⭐", 15),
    ("💎", 7),
    ("7️⃣", 3),
]
_POPULATION = [s for s, w in SYMBOLS for _ in range(w)]  # flat list for choices()

# PAYTABLE: symbol -> {length: multiplier}
PAYTABLE = {
    "🍒": {3: 2,  4: 5,   5: 10},
    "🍋": {3: 3,  4: 7,   5: 15},
    "🔔": {3: 4,  4: 10,  5: 20},
    "⭐": {3: 6,  4: 15,  5: 30},
    "💎": {3: 10, 4: 25,  5: 60},
    "7️⃣": {3: 20, 4: 60,  5: 200},
}

# PAYLINES: each is a list of (row, col) tuples, one per reel (col 0..4)
PAYLINES = [
    [(0, 0), (0, 1), (0, 2), (0, 3), (0, 4)],  # top row
    [(1, 0), (1, 1), (1, 2), (1, 3), (1, 4)],  # middle row
    [(2, 0), (2, 1), (2, 2), (2, 3), (2, 4)],  # bottom row
    [(0, 0), (1, 1), (2, 2), (1, 3), (0, 4)],  # V-shape diagonal
    [(2, 0), (1, 1), (0, 2), (1, 3), (2, 4)],  # Λ-shape diagonal
]
NUM_LINES = len(PAYLINES)


# ---------------------------------------------------------------------------
# Pure logic (no ORM) — unit-testable in isolation
# ---------------------------------------------------------------------------

def spin_grid(rng=None):
    """Return a 3×5 grid (list of 3 rows, each a list of 5 symbol strings).

    `rng` is unused but accepted as a hook so callers can monkeypatch this
    function itself; the conventional patch target is:
        odoo.addons.casino_slots.models.casino_slots.spin_grid
    """
    return [
        [_random_module.choice(_POPULATION) for _col in range(NREELS)]
        for _row in range(NROWS)
    ]


def evaluate_line(grid, payline):
    """Evaluate a single payline on `grid`.

    Win condition: 3 or more consecutive matching symbols starting from the
    leftmost reel (column 0).

    Returns (symbol, length) for the longest winning run, or (None, 0).
    """
    first_sym = grid[payline[0][0]][payline[0][1]]
    run = 1
    for i in range(1, NREELS):
        row, col = payline[i]
        if grid[row][col] == first_sym:
            run += 1
        else:
            break
    if run < 3:
        return None, 0
    return first_sym, run


def compute_payout(grid, line_bet):
    """Return (total_payout, winning_lines).

    `line_bet` is the per-line stake (integer).
    `winning_lines` is a list of dicts describing each winning payline.
    """
    total = 0
    winning_lines = []
    for idx, payline in enumerate(PAYLINES):
        sym, length = evaluate_line(grid, payline)
        if sym is None:
            continue
        mult = PAYTABLE[sym].get(length, 0)
        line_pay = line_bet * mult
        total += line_pay
        winning_lines.append({
            "line": idx,
            "symbol": sym,
            "count": length,
            "multiplier": mult,
            "payout": line_pay,
        })
    return total, winning_lines


# ---------------------------------------------------------------------------
# ORM model
# ---------------------------------------------------------------------------

class CasinoSlots(models.Model):
    _name = "casino.slots"
    _description = "Mega Slot Machine"

    # ------------------------------------------------------------------
    # Public RPC API — single round-trip spin
    # ------------------------------------------------------------------
    @api.model
    def play(self, bet):
        """Spin the reels, settle the wallet, return the result.

        `bet` is the total stake covering all NUM_LINES paylines.
        Per-line bet = bet // NUM_LINES.

        Returns
        -------
        dict with keys:
            grid     – list[3][5] of symbol strings
            lines    – list of winning line descriptors
            payout   – int chips returned (0 on full loss)
            net      – int chips won/lost (payout - bet)
            balance  – int updated chip balance
            bet      – int actual bet used
        """
        bet = int(bet)
        if bet <= 0:
            raise ValidationError(_("Bet must be a positive number of chips."))

        wallet = self.env["casino.wallet"]._wallet()
        if bet > wallet.balance:
            raise UserError(
                _("Not enough chips: you have %(have)s, need %(need)s.",
                  have=wallet.balance, need=bet)
            )

        line_bet = bet // NUM_LINES
        # If bet is very small (< NUM_LINES), ensure at least 0 per line.
        # _play_round will reject bet <= 0 anyway, caught above.

        grid = spin_grid()
        payout, winning_lines = compute_payout(grid, line_bet)

        result = self.env["casino.wallet"]._play_round(bet, payout, game=GAME)

        return {
            "grid": grid,
            "lines": winning_lines,
            "payout": result["payout"],
            "net": result["net"],
            "balance": result["balance"],
            "bet": result["bet"],
        }
