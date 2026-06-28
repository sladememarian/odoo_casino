# -*- coding: utf-8 -*-
"""
Five-Card Draw Poker — server-authoritative round model.

Card format: [rank, suit]  (rank in A,2..10,J,Q,K; suit in S,H,D,C)

Dealer rule: after the player draws, the dealer evaluates its hand and
discards/draws to beat at least a pair.  Specifically, if the dealer holds
a pair or better it stands pat; otherwise it discards all five cards and
draws five new ones from the remaining deck.

Pay table (total returned per unit of stake, on a WIN over the dealer):
  Royal flush       100x
  Straight flush     50x
  Four of a kind     20x
  Full house          8x
  Flush               6x
  Straight            4x
  Three of a kind     3x
  Two pair            2x
  Pair / High card    2x   (any winning hand pays at least even money)
  Push (tie)          1x   (stake returned)
  Lose                0x
"""
import random
from collections import Counter

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.translate import _

GAME = "poker"

# ---------------------------------------------------------------------------
# Deck helpers
# ---------------------------------------------------------------------------
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
SUITS = ["S", "H", "D", "C"]

# Numeric rank for comparison / straight detection (Ace high = 14; the wheel
# A-2-3-4-5 is handled specially in _straight_high()).
RANK_VALUE = {
    "2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7, "8": 8, "9": 9,
    "10": 10, "J": 11, "Q": 12, "K": 13, "A": 14,
}

# Hand-category constants (higher = better)
HIGH_CARD       = 1
PAIR            = 2
TWO_PAIR        = 3
THREE_OF_A_KIND = 4
STRAIGHT        = 5
FLUSH           = 6
FULL_HOUSE      = 7
FOUR_OF_A_KIND  = 8
STRAIGHT_FLUSH  = 9
ROYAL_FLUSH     = 10

HAND_NAMES = {
    HIGH_CARD:       "High Card",
    PAIR:            "Pair",
    TWO_PAIR:        "Two Pair",
    THREE_OF_A_KIND: "Three of a Kind",
    STRAIGHT:        "Straight",
    FLUSH:           "Flush",
    FULL_HOUSE:      "Full House",
    FOUR_OF_A_KIND:  "Four of a Kind",
    STRAIGHT_FLUSH:  "Straight Flush",
    ROYAL_FLUSH:     "Royal Flush",
}

# Pay-table: category -> total multiplier returned on a WIN
PAY_TABLE = {
    HIGH_CARD:       2,
    PAIR:            2,
    TWO_PAIR:        2,
    THREE_OF_A_KIND: 3,
    STRAIGHT:        4,
    FLUSH:           6,
    FULL_HOUSE:      8,
    FOUR_OF_A_KIND:  20,
    STRAIGHT_FLUSH:  50,
    ROYAL_FLUSH:     100,
}


def fresh_deck():
    """Build and shuffle a 52-card deck.  Module-level so tests can patch it."""
    deck = [[r, s] for s in SUITS for r in RANKS]
    random.shuffle(deck)
    return deck


# ---------------------------------------------------------------------------
# Hand evaluator (pure, no ORM)
# ---------------------------------------------------------------------------

def _rank_values(cards5):
    """Return sorted (descending) numeric values for 5 cards, Ace high = 14."""
    return sorted([RANK_VALUE[r] for r, _s in cards5], reverse=True)


def _is_flush(cards5):
    suits = [s for _r, s in cards5]
    return len(set(suits)) == 1


def _straight_high(vals):
    """
    Given sorted-descending values (Ace=14), return the high card of a straight
    or 0 if not a straight.  Handles the wheel (A-2-3-4-5, high=5).
    """
    # Standard straight
    if vals[0] - vals[4] == 4 and len(set(vals)) == 5:
        return vals[0]
    # Wheel: A,5,4,3,2  -> sorted desc = [14,5,4,3,2]
    if vals == [14, 5, 4, 3, 2]:
        return 5
    return 0


def evaluate(cards5):
    """
    Evaluate a 5-card hand.
    Returns (category, *tiebreakers) tuple and a human-readable name.
    The tuple is directly comparable: higher tuple = stronger hand.
    """
    vals = _rank_values(cards5)
    flush = _is_flush(cards5)
    straight_high = _straight_high(vals)
    counts = Counter(vals)
    # groups: list of (count, value) sorted by count desc, then value desc
    groups = sorted(counts.items(), key=lambda cv: (cv[1], cv[0]), reverse=True)
    groups = sorted(groups, key=lambda cv: (cv[1], cv[0]), reverse=True)
    # re-sort: primary by count descending, secondary by value descending
    groups = sorted(counts.items(), key=lambda cv: (cv[1], cv[0]), reverse=True)

    freq = sorted(counts.values(), reverse=True)  # e.g. [4,1] for quads

    # Tiebreaker sequence: values ordered by frequency then by rank value
    tb = []
    for count in sorted(set(freq), reverse=True):
        grp = sorted([v for v, c in counts.items() if c == count], reverse=True)
        tb.extend(grp)

    if straight_high and flush:
        if straight_high == 14:
            return (ROYAL_FLUSH, straight_high), HAND_NAMES[ROYAL_FLUSH]
        return (STRAIGHT_FLUSH, straight_high), HAND_NAMES[STRAIGHT_FLUSH]

    if freq == [4, 1]:
        return (FOUR_OF_A_KIND, *tb), HAND_NAMES[FOUR_OF_A_KIND]

    if freq == [3, 2]:
        return (FULL_HOUSE, *tb), HAND_NAMES[FULL_HOUSE]

    if flush:
        return (FLUSH, *vals), HAND_NAMES[FLUSH]

    if straight_high:
        return (STRAIGHT, straight_high), HAND_NAMES[STRAIGHT]

    if freq == [3, 1, 1]:
        return (THREE_OF_A_KIND, *tb), HAND_NAMES[THREE_OF_A_KIND]

    if freq == [2, 2, 1]:
        return (TWO_PAIR, *tb), HAND_NAMES[TWO_PAIR]

    if freq == [2, 1, 1, 1]:
        return (PAIR, *tb), HAND_NAMES[PAIR]

    return (HIGH_CARD, *vals), HAND_NAMES[HIGH_CARD]


def compare(hand_a, hand_b):
    """Compare two 5-card hands.  Returns 1 if A wins, -1 if B wins, 0 for tie."""
    score_a, _name_a = evaluate(hand_a)
    score_b, _name_b = evaluate(hand_b)
    if score_a > score_b:
        return 1
    if score_a < score_b:
        return -1
    return 0


# ---------------------------------------------------------------------------
# Dealer strategy: stand pat on pair-or-better, otherwise replace all 5
# ---------------------------------------------------------------------------

def _dealer_has_pair_or_better(cards5):
    score, _ = evaluate(cards5)
    return score[0] >= PAIR


# ---------------------------------------------------------------------------
# ORM Model
# ---------------------------------------------------------------------------

class CasinoPokerRound(models.Model):
    _name = "casino.poker.round"
    _description = "Five-Card Draw Poker Round"
    _order = "id desc"

    user_id = fields.Many2one(
        "res.users", required=True, index=True, default=lambda s: s.env.user,
        ondelete="cascade",
    )
    bet = fields.Integer(required=True)
    deck = fields.Json(default=list)
    player = fields.Json(default=list)
    dealer = fields.Json(default=list)
    status = fields.Selection(
        [("draw", "Draw Phase"), ("done", "Finished")], default="draw"
    )
    outcome = fields.Char()
    payout = fields.Integer(default=0)
    drawn = fields.Boolean(default=False)

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------
    def _card(self, c):
        return {"rank": c[0], "suit": c[1]}

    def _public(self):
        self.ensure_one()
        done = self.status == "done"
        player_cards = [self._card(c) for c in self.player]
        if done:
            dealer_cards = [self._card(c) for c in self.dealer]
            _dscore, dealer_rank_name = evaluate(self.dealer)
        else:
            dealer_cards = [{"down": True} for _ in self.dealer]
            dealer_rank_name = None

        _pscore, player_rank_name = evaluate(self.player)
        balance = self.env["casino.wallet"]._wallet().balance
        return {
            "round_id": self.id,
            "bet": self.bet,
            "player": player_cards,
            "player_rank": player_rank_name,
            "dealer": dealer_cards,
            "dealer_rank": dealer_rank_name,
            "status": self.status,
            "outcome": self.outcome or False,
            "payout": self.payout,
            "balance": balance,
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _guard(self):
        self.ensure_one()
        if self.user_id != self.env.user:
            raise UserError(_("This is not your game."))
        if self.status == "done":
            raise UserError(_("This round is already finished."))

    # ------------------------------------------------------------------
    # Public RPC API
    # ------------------------------------------------------------------
    @api.model
    def deal(self, bet):
        bet = int(bet)
        if bet <= 0:
            raise ValidationError(_("Place a positive bet first."))
        wallet = self.env["casino.wallet"]._wallet()
        wallet._debit(bet, kind="bet", game=GAME)  # raises UserError if insufficient

        deck = fresh_deck()
        # Deal 5 to player, 5 to dealer (alternating from end of deck)
        player = [deck.pop() for _ in range(5)]
        dealer = [deck.pop() for _ in range(5)]

        rnd = self.create({
            "bet": bet,
            "deck": deck,
            "player": player,
            "dealer": dealer,
            "status": "draw",
        })
        return rnd._public()

    @api.model
    def draw(self, round_id, holds):
        """
        holds: list of 5 booleans — True means keep that card.
        Replaces non-held player cards, then dealer acts and hand is resolved.
        """
        rnd = self.browse(round_id)
        rnd._guard()
        if rnd.drawn:
            raise UserError(_("Cards have already been drawn this round."))

        # Validate holds
        if not isinstance(holds, (list, tuple)) or len(holds) != 5:
            raise ValidationError(_("Must pass exactly 5 hold flags."))

        # fields.Json returns False for an emptied list, so guard with `or []`
        deck = list(rnd.deck or [])
        player = list(rnd.player or [])

        # Replace non-held player cards
        for i, keep in enumerate(holds):
            if not keep:
                player[i] = deck.pop()

        # Dealer strategy: stand pat on pair-or-better, else replace all 5
        dealer = list(rnd.dealer)
        if not _dealer_has_pair_or_better(dealer):
            dealer = [deck.pop() for _ in range(5)]

        # Settle
        result = compare(player, dealer)
        if result > 0:
            # Player wins — pay table based on player's hand
            pscore, _pname = evaluate(player)
            cat = pscore[0]
            mult = PAY_TABLE.get(cat, 2)
            payout = rnd.bet * mult
            outcome = "win"
        elif result < 0:
            payout = 0
            outcome = "lose"
        else:
            payout = rnd.bet  # push: stake back
            outcome = "push"

        rnd.player = player
        rnd.dealer = dealer
        rnd.deck = deck
        rnd.drawn = True
        rnd.outcome = outcome
        rnd.payout = payout
        rnd.status = "done"

        if outcome == "win":
            self.env["casino.wallet"]._wallet()._credit(payout, kind="win", game=GAME)
        elif outcome == "push":
            self.env["casino.wallet"]._wallet()._credit(payout, kind="win", game=GAME)

        return rnd._public()
