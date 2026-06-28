# -*- coding: utf-8 -*-
import random

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.translate import _

GAME = "blackjack"
DEALER_STANDS_ON = 17

# ---------------------------------------------------------------------------
# Pure logic (no ORM) -- unit-testable in isolation.
# A card is a 2-tuple/list: (rank, suit) with rank in A,2..10,J,Q,K.
# ---------------------------------------------------------------------------
RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"]
SUITS = ["S", "H", "D", "C"]


def card_value(rank):
    if rank in ("J", "Q", "K"):
        return 10
    if rank == "A":
        return 11
    return int(rank)


def hand_value(cards):
    """Best blackjack total for `cards`, demoting aces from 11 to 1 as needed."""
    total = sum(card_value(r) for r, _s in cards)
    aces = sum(1 for r, _s in cards if r == "A")
    while total > 21 and aces:
        total -= 10
        aces -= 1
    return total


def is_blackjack(cards):
    return len(cards) == 2 and hand_value(cards) == 21


def is_bust(cards):
    return hand_value(cards) > 21


def fresh_deck():
    deck = [[r, s] for s in SUITS for r in RANKS]
    random.shuffle(deck)
    return deck


def settle_outcome(player, dealer):
    """Return ('win'|'lose'|'push'|'blackjack', payout_multiplier_on_stake).

    payout multiplier is the TOTAL returned per unit of stake:
      blackjack -> 2.5, win -> 2.0, push -> 1.0, lose -> 0.0
    """
    p, d = hand_value(player), hand_value(dealer)
    p_bj, d_bj = is_blackjack(player), is_blackjack(dealer)
    if p > 21:
        return "lose", 0.0
    if p_bj and not d_bj:
        return "blackjack", 2.5
    if d_bj and not p_bj:
        return "lose", 0.0
    if d > 21:
        return "win", 2.0
    if p > d:
        return "win", 2.0
    if p < d:
        return "lose", 0.0
    return "push", 1.0


class CasinoBlackjackRound(models.Model):
    _name = "casino.blackjack.round"
    _description = "Blackjack Round"
    _order = "id desc"

    user_id = fields.Many2one(
        "res.users", required=True, index=True, default=lambda s: s.env.user,
        ondelete="cascade",
    )
    bet = fields.Integer(required=True)
    doubled = fields.Boolean(default=False)
    deck = fields.Json(default=list)
    player = fields.Json(default=list)
    dealer = fields.Json(default=list)
    status = fields.Selection(
        [("player", "Player Turn"), ("done", "Finished")], default="player"
    )
    outcome = fields.Char()
    payout = fields.Integer(default=0)

    # ------------------------------------------------------------------
    # Serialization for the front-end
    # ------------------------------------------------------------------
    def _card(self, c):
        return {"rank": c[0], "suit": c[1]}

    def _public(self):
        self.ensure_one()
        done = self.status == "done"
        player_cards = [self._card(c) for c in self.player]
        if done:
            dealer_cards = [self._card(c) for c in self.dealer]
            dealer_total = hand_value(self.dealer)
        else:
            # hide the hole card
            dealer_cards = [self._card(self.dealer[0]), {"down": True}]
            dealer_total = card_value(self.dealer[0][0])
        balance = self.env["casino.wallet"]._wallet().balance
        return {
            "round_id": self.id,
            "bet": self.bet,
            "doubled": self.doubled,
            "player": player_cards,
            "player_total": hand_value(self.player),
            "dealer": dealer_cards,
            "dealer_total": dealer_total,
            "status": self.status,
            "outcome": self.outcome or False,
            "payout": self.payout,
            "can_double": (not done and len(self.player) == 2),
            "balance": balance,
        }

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _draw(self, hand):
        deck = list(self.deck)
        card = deck.pop()
        hand = list(hand) + [card]
        self.deck = deck
        return hand

    def _guard(self):
        self.ensure_one()
        if self.user_id != self.env.user:
            raise UserError(_("This is not your game."))
        if self.status == "done":
            raise UserError(_("This round is already finished."))

    def _resolve(self):
        """Play out the dealer, settle the wallet, mark done."""
        self.ensure_one()
        # Dealer only draws when the player neither busted nor holds a natural
        # blackjack (a natural is settled against the dealer's first two cards).
        if not is_bust(self.player) and not is_blackjack(self.player):
            dealer = list(self.dealer)
            while hand_value(dealer) < DEALER_STANDS_ON:
                deck = list(self.deck)
                dealer.append(deck.pop())
                self.deck = deck
            self.dealer = dealer
        outcome, mult = settle_outcome(self.player, self.dealer)
        payout = int(round(self.bet * mult))
        self.outcome = outcome
        self.payout = payout
        self.status = "done"
        if payout > 0:
            self.env["casino.wallet"]._wallet()._credit(payout, kind="win", game=GAME)
        return self._public()

    # ------------------------------------------------------------------
    # Public RPC API
    # ------------------------------------------------------------------
    @api.model
    def deal(self, bet):
        bet = int(bet)
        if bet <= 0:
            raise ValidationError(_("Place a positive bet first."))
        wallet = self.env["casino.wallet"]._wallet()
        wallet._debit(bet, kind="bet", game=GAME)  # raises if insufficient

        deck = fresh_deck()
        player = [deck.pop(), deck.pop()]
        dealer = [deck.pop(), deck.pop()]
        rnd = self.create({
            "bet": bet, "deck": deck, "player": player, "dealer": dealer,
            "status": "player",
        })
        # naturals resolve immediately
        if is_blackjack(player) or is_blackjack(dealer):
            return rnd._resolve()
        return rnd._public()

    @api.model
    def hit(self, round_id):
        rnd = self.browse(round_id)
        rnd._guard()
        rnd.player = rnd._draw(rnd.player)
        if is_bust(rnd.player):
            return rnd._resolve()
        return rnd._public()

    @api.model
    def stand(self, round_id):
        rnd = self.browse(round_id)
        rnd._guard()
        return rnd._resolve()

    @api.model
    def double(self, round_id):
        rnd = self.browse(round_id)
        rnd._guard()
        if len(rnd.player) != 2:
            raise UserError(_("You can only double on your first two cards."))
        wallet = self.env["casino.wallet"]._wallet()
        wallet._debit(rnd.bet, kind="bet", game=GAME)  # match the original stake
        rnd.bet *= 2
        rnd.doubled = True
        rnd.player = rnd._draw(rnd.player)
        return rnd._resolve()
