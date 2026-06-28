# -*- coding: utf-8 -*-
"""
Casino — Hokm (Court Piece) round model.

Hakem choice: player 0 (the human) is always the hakem for simplicity.
Teams: A = seats 0 & 2 (human + partner), B = seats 1 & 3 (opponents).
Trump calling: hakem receives 5 cards first, picks suit, then all 13 dealt.
Scoring: first team to 7 tricks wins. Kot (7-0 sweep) pays 3x bet.
Payout: win→ bet*2, kot→ bet*3, loss→ 0. Debit on start, credit on win.
Bot AI: follow suit if possible; try to win trick if partner isn't already winning;
        else discard lowest card. Fully deterministic once the deck is fixed.
Patch point: replace `fresh_deck` at module level to control deals in tests.
"""

import random

from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.translate import _

GAME = "hokm"

# ---------------------------------------------------------------------------
# Pure logic — no ORM, unit-testable in isolation
# ---------------------------------------------------------------------------
RANKS = ["2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K", "A"]
SUITS = ["S", "H", "D", "C"]
RANK_VALUE = {r: i for i, r in enumerate(RANKS)}   # 2=0 … A=12


def card_rank_value(rank: str) -> int:
    """Numeric ordering of ranks: 2 (lowest) … A (highest)."""
    return RANK_VALUE[rank]


def fresh_deck():
    """Return a freshly-shuffled 52-card deck as a list of [rank, suit] lists.

    Each card is a 2-element list so it survives JSON round-trips through
    ``fields.Json``. Pop from the end to deal.
    """
    deck = [[r, s] for s in SUITS for r in RANKS]
    random.shuffle(deck)
    return deck


def legal_moves(hand, lead_suit):
    """Return the subset of *hand* that are legal to play.

    Must follow *lead_suit* if the player holds any card of that suit.
    If lead_suit is None (player is leading), all cards are legal.

    ``hand`` is a list of [rank, suit] lists.
    Returns a list of [rank, suit] lists (may be the whole hand).
    """
    if lead_suit is None:
        return list(hand)
    same = [c for c in hand if c[1] == lead_suit]
    return same if same else list(hand)


def trick_winner(trick_cards, lead_suit: str, trump: str) -> int:
    """Return the seat index (0-3) of the trick winner.

    ``trick_cards`` is a list of 4 elements: each element is either
    [rank, suit] (a played card) or None (should not happen once trick is
    complete, but guard defensively).

    Winning rule:
      1. The highest trump card (if any trump was played) wins.
      2. Otherwise, the highest card of the lead suit wins.
    """
    best_seat = None
    best_is_trump = False
    best_value = -1

    for seat, card in enumerate(trick_cards):
        if card is None:
            continue
        rank, suit = card[0], card[1]
        is_trump = suit == trump
        val = card_rank_value(rank)

        if best_seat is None:
            best_seat = seat
            best_is_trump = is_trump
            best_value = val
        elif is_trump and not best_is_trump:
            # trump beats non-trump
            best_seat = seat
            best_is_trump = True
            best_value = val
        elif is_trump and best_is_trump and val > best_value:
            # higher trump beats lower trump
            best_seat = seat
            best_value = val
        elif not is_trump and not best_is_trump and suit == lead_suit and val > best_value:
            # higher lead-suit card beats lower lead-suit card
            best_seat = seat
            best_value = val
        # else: current best stays (off-suit non-trump can never win)

    return best_seat


# ---------------------------------------------------------------------------
# Bot AI helpers
# ---------------------------------------------------------------------------

def _bot_choose_card(hand, lead_suit, trump, trick_cards, my_seat, partner_seat):
    """Deterministic bot card selection.

    Strategy (in priority order):
    1. Must follow lead suit (legal_moves enforces it).
    2. If partner is currently winning the trick, dump our lowest card.
    3. Try to win with the lowest winning card.
    4. If we cannot win, dump our lowest card.
    """
    playable = legal_moves(hand, lead_suit)
    if not playable:
        return hand[0]  # safety; should never happen

    # Determine who is currently winning (among cards played so far)
    current_winner = None
    for seat, c in enumerate(trick_cards):
        if c is not None:
            current_winner = trick_winner(trick_cards, lead_suit, trump)
            break

    partner_winning = (current_winner is not None and current_winner == partner_seat)

    def sort_key(c):
        return card_rank_value(c[0])

    if partner_winning:
        # Partner is winning — dump our lowest card
        return min(playable, key=sort_key)

    # Try to win the trick
    # Current best (what we need to beat)
    if current_winner is not None:
        winning_card = trick_cards[current_winner]
        win_rank, win_suit = winning_card[0], winning_card[1]
        win_is_trump = win_suit == trump
        win_val = card_rank_value(win_rank)

        candidates = []
        for c in playable:
            r, s = c[0], c[1]
            is_trump = s == trump
            val = card_rank_value(r)
            if is_trump and (not win_is_trump or val > win_val):
                candidates.append(c)
            elif not is_trump and not win_is_trump and s == lead_suit and val > win_val:
                candidates.append(c)

        if candidates:
            return min(candidates, key=sort_key)  # lowest winning card

    # We cannot beat the current winner (or we are leading) — dump lowest
    return min(playable, key=sort_key)


# ---------------------------------------------------------------------------
# ORM model
# ---------------------------------------------------------------------------

class CasinoHokmRound(models.Model):
    _name = "casino.hokm.round"
    _description = "Hokm Round"
    _order = "id desc"

    user_id = fields.Many2one(
        "res.users", required=True, index=True,
        default=lambda s: s.env.user, ondelete="cascade",
    )
    bet = fields.Integer(required=True)
    # JSON blobs: lists of [rank, suit] per seat (index 0=human, 1=bot-L, 2=bot-partner, 3=bot-R)
    hands = fields.Json(default=list)        # list of 4 hands
    trump = fields.Char()                    # "S"|"H"|"D"|"C" or False
    # Current trick: list of 4 items, each [rank, suit] or null
    current_trick = fields.Json(default=list)
    # Whose turn it is: seat index 0-3
    turn = fields.Integer(default=0)
    # Lead seat for the current trick
    lead_seat = fields.Integer(default=0)
    # Lead suit for the current trick (Char, False when trick just started)
    lead_suit = fields.Char()
    # Hakem seat (always 0 = human in this implementation)
    hakem = fields.Integer(default=0)
    # Tricks won per team: [team_A_tricks, team_B_tricks]
    tricks = fields.Json(default=lambda: [0, 0])
    status = fields.Selection(
        [("trump", "Calling Trump"), ("play", "Playing"), ("done", "Finished")],
        default="trump",
    )
    outcome = fields.Char()
    payout = fields.Integer(default=0)

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------
    def _card(self, c):
        return {"rank": c[0], "suit": c[1]}

    def _trick_public(self):
        """Current trick as 4-element list of card dicts or None."""
        trick = list(self.current_trick) if self.current_trick else [None, None, None, None]
        result = []
        for c in trick:
            result.append(self._card(c) if c else None)
        return result

    def _public(self):
        self.ensure_one()
        hands = self.hands or [[], [], [], []]
        # Compute legal moves for the human (seat 0) during play phase
        legal = []
        if self.status == "play" and self.turn == 0:
            lead = self.lead_suit or None
            legal = [self._card(c) for c in legal_moves(hands[0], lead)]
        elif self.status == "trump":
            # During trump-calling phase show first 5 cards as legal
            legal = [self._card(c) for c in hands[0]]

        balance = self.env["casino.wallet"]._wallet().balance
        return {
            "round_id": self.id,
            "bet": self.bet,
            "status": self.status,
            "trump": self.trump or False,
            "hakem": self.hakem,
            "turn": self.turn,
            "lead_seat": self.lead_seat,
            "lead_suit": self.lead_suit or False,
            # Human hand face-up
            "hand": [self._card(c) for c in hands[0]],
            # Other seats — only count + backs
            "hand_counts": [len(h) for h in hands],
            # Current trick cards (4 slots, None if not played yet)
            "trick": self._trick_public(),
            # Tricks won: [team_A, team_B]
            "tricks": list(self.tricks) if self.tricks else [0, 0],
            "legal": legal,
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

    def _team(self, seat):
        """Return 0 (team A: seats 0&2) or 1 (team B: seats 1&3)."""
        return 0 if seat % 2 == 0 else 1

    def _partner(self, seat):
        return (seat + 2) % 4

    def _next_seat(self, seat):
        return (seat + 1) % 4

    def _complete_trick(self):
        """Resolve a completed trick, update state, set next leader."""
        self.ensure_one()
        trick = list(self.current_trick)
        trump = self.trump
        lead_suit = self.lead_suit
        winner = trick_winner(trick, lead_suit, trump)
        team = self._team(winner)
        tricks = list(self.tricks)
        tricks[team] += 1
        self.tricks = tricks
        # Check for game end
        if tricks[0] >= 7 or tricks[1] >= 7:
            return self._settle()
        # Start new trick
        self.current_trick = [None, None, None, None]
        self.lead_seat = winner
        self.turn = winner
        self.lead_suit = False
        return False  # game continues

    def _settle(self):
        """Game is over; determine outcome and credit winner."""
        self.ensure_one()
        tricks = list(self.tricks)
        team_a, team_b = tricks[0], tricks[1]
        if team_a >= 7:
            # Human team wins
            if team_b == 0:
                # Kot (7-0 sweep): pay 3x
                payout = self.bet * 3
                outcome = "kot"
            else:
                payout = self.bet * 2
                outcome = "win"
            self.env["casino.wallet"]._wallet()._credit(payout, kind="win", game=GAME)
        else:
            payout = 0
            outcome = "lose"
        self.outcome = outcome
        self.payout = payout
        self.status = "done"
        return True  # game ended

    def _play_card_for_seat(self, seat, card):
        """Apply a single card play for `seat`. Updates hands and current_trick."""
        hands = [list(h) for h in self.hands]
        trick = list(self.current_trick)
        hand = hands[seat]

        # Set lead suit on first card of trick
        if all(c is None for c in trick):
            self.lead_suit = card[1]

        # Remove card from hand
        hand_tuples = [tuple(c) for c in hand]
        card_tuple = tuple(card)
        if card_tuple not in hand_tuples:
            raise UserError(_("Card not found in hand."))
        idx = hand_tuples.index(card_tuple)
        hand.pop(idx)
        hands[seat] = hand
        trick[seat] = list(card)
        self.hands = hands
        self.current_trick = trick

    def _advance_bots(self):
        """Play bot turns (seats 1, 2, 3) until it's the human's turn (0) or
        the current trick completes and the human must lead the next one."""
        self.ensure_one()
        while True:
            if self.status == "done":
                break
            turn = self.turn
            if turn == 0:
                break  # human's turn

            # Bot plays a card
            hands = self.hands or [[], [], [], []]
            hand = list(hands[turn])
            if not hand:
                # No more cards: trick must be complete already
                break

            trick = list(self.current_trick) if self.current_trick else [None] * 4
            lead_suit = self.lead_suit or None
            partner_seat = self._partner(turn)
            card = _bot_choose_card(hand, lead_suit, self.trump, trick, turn, partner_seat)

            self._play_card_for_seat(turn, card)

            # Is the trick complete? (all 4 seats played)
            trick_now = list(self.current_trick)
            if all(c is not None for c in trick_now):
                ended = self._complete_trick()
                if ended or self.status == "done":
                    break
                # After _complete_trick the turn/lead_seat is reset; continue
                # If next leader is seat 0, loop will stop at top
                continue

            # Advance turn
            self.turn = self._next_seat(self.turn)

    # ------------------------------------------------------------------
    # Public RPC API
    # ------------------------------------------------------------------

    @api.model
    def start(self, bet):
        """Begin a Hokm round: debit bet, deal 5 cards to hakem, await trump call.

        Hakem is always seat 0 (the human player).
        """
        bet = int(bet)
        if bet <= 0:
            raise ValidationError(_("Place a positive bet first."))
        wallet = self.env["casino.wallet"]._wallet()
        wallet._debit(bet, kind="bet", game=GAME)

        deck = fresh_deck()
        # Deal 5 cards to hakem (seat 0) so they can call trump
        hands = [[], [], [], []]
        for _i in range(5):
            hands[0].append(deck.pop())

        rnd = self.create({
            "bet": bet,
            "hands": hands,
            "trump": False,
            "current_trick": [None, None, None, None],
            "turn": 0,
            "lead_seat": 0,
            "lead_suit": False,
            "hakem": 0,
            "tricks": [0, 0],
            "status": "trump",
        })
        # Store the remainder of the deck in a temporary field via the hands Json
        # We store deck as a 5th element of hands list so we can retrieve it in call_trump
        # Actually, we need to store deck separately. Use a separate Json field trick.
        # Re-approach: store deck in current_trick temporarily won't work.
        # Best: just store remaining deck in `hands` as hands[4] (5th element, never seat).
        hands_with_deck = list(hands) + [deck]
        rnd.hands = hands_with_deck
        return rnd._public()

    @api.model
    def call_trump(self, round_id, suit):
        """Human hakem calls trump suit; deal remaining 8 cards to each player."""
        rnd = self.browse(round_id)
        rnd._guard()
        if rnd.status != "trump":
            raise UserError(_("Trump has already been called."))
        if suit not in SUITS:
            raise ValidationError(_("Invalid suit. Choose S, H, D, or C."))

        # Recover deck from hands[4]
        stored = list(rnd.hands)
        if len(stored) != 5:
            raise UserError(_("Round state corrupted."))
        deck = list(stored[4])
        hands = [list(h) for h in stored[:4]]

        rnd.trump = suit

        # Deal remaining 8 cards to hakem (seat 0), then 13 each to seats 1-3
        # Hakem has 5 already; deal 8 more to complete their 13
        for _i in range(8):
            hands[0].append(deck.pop())
        # Deal 13 cards to each of seats 1, 2, 3
        for seat in range(1, 4):
            for _i in range(13):
                hands[seat].append(deck.pop())

        rnd.hands = hands
        rnd.status = "play"
        rnd.turn = 0       # hakem leads first
        rnd.lead_seat = 0
        rnd.current_trick = [None, None, None, None]

        # If bots somehow should go first (not the case here since hakem leads),
        # advance bots. Hakem always leads first so turn=0 already stops immediately.
        return rnd._public()

    @api.model
    def play_card(self, round_id, card):
        """Human plays a card. card = {"rank": "A", "suit": "S"}."""
        rnd = self.browse(round_id)
        rnd._guard()
        if rnd.status != "play":
            raise UserError(_("Not in playing phase."))
        if rnd.turn != 0:
            raise UserError(_("It is not your turn."))

        card_list = [card["rank"], card["suit"]]

        # Validate card is in human hand
        hand = list(rnd.hands[0]) if rnd.hands else []
        hand_tuples = [tuple(c) for c in hand]
        if tuple(card_list) not in hand_tuples:
            raise UserError(_("That card is not in your hand."))

        # Enforce suit-following
        lead = rnd.lead_suit or None
        playable = legal_moves(hand, lead)
        playable_tuples = [tuple(c) for c in playable]
        if tuple(card_list) not in playable_tuples:
            raise UserError(_("You must follow suit if you hold a card of the lead suit."))

        # Play the card
        rnd._play_card_for_seat(0, card_list)

        # Check if trick is complete
        trick = list(rnd.current_trick)
        if all(c is not None for c in trick):
            ended = rnd._complete_trick()
            if ended or rnd.status == "done":
                return rnd._public()
            # New trick started; advance bots until human must act
            rnd._advance_bots()
        else:
            # Trick not complete; advance turn to next seat and let bots play
            rnd.turn = rnd._next_seat(0)
            rnd._advance_bots()

        return rnd._public()
