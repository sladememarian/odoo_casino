# -*- coding: utf-8 -*-
"""
Tests for the Five-Card Draw poker module.

Pure evaluator tests + integration tests against the wallet.
Deck stacking: fresh_deck() returns a list popped from the end,
so _stack([c1, c2, ...]) reverses the list so c1 is dealt first.
deal() pops 5 for player then 5 for dealer.
draw() pops replacements left-to-right for non-held player cards, then
      pops 5 for the dealer if dealer needs to replace.
"""
from unittest.mock import patch

from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged

from odoo.addons.casino_poker.models.casino_poker import (
    evaluate,
    compare,
    HIGH_CARD,
    PAIR,
    TWO_PAIR,
    THREE_OF_A_KIND,
    STRAIGHT,
    FLUSH,
    FULL_HOUSE,
    FOUR_OF_A_KIND,
    STRAIGHT_FLUSH,
    ROYAL_FLUSH,
)

# ---------------------------------------------------------------------------
# Pure evaluator tests
# ---------------------------------------------------------------------------

@tagged("post_install", "-at_install", "casino", "casino_poker")
class TestPokerEvaluator(TransactionCase):
    """Exhaustive hand evaluator tests — no ORM used."""

    def _eval(self, cards):
        score, name = evaluate(cards)
        return score[0], name, score

    # --- category detection ---

    def test_royal_flush(self):
        hand = [["A","S"],["K","S"],["Q","S"],["J","S"],["10","S"]]
        cat, name, score = self._eval(hand)
        self.assertEqual(cat, ROYAL_FLUSH)
        self.assertEqual(name, "Royal Flush")

    def test_straight_flush(self):
        hand = [["9","H"],["8","H"],["7","H"],["6","H"],["5","H"]]
        cat, name, score = self._eval(hand)
        self.assertEqual(cat, STRAIGHT_FLUSH)
        self.assertEqual(name, "Straight Flush")
        self.assertEqual(score[1], 9)  # high card is 9

    def test_straight_flush_wheel_not_royal(self):
        # A-2-3-4-5 of same suit = straight flush (wheel), high=5
        hand = [["A","D"],["2","D"],["3","D"],["4","D"],["5","D"]]
        cat, name, score = self._eval(hand)
        self.assertEqual(cat, STRAIGHT_FLUSH)
        self.assertEqual(score[1], 5)

    def test_four_of_a_kind(self):
        hand = [["7","S"],["7","H"],["7","D"],["7","C"],["K","S"]]
        cat, name, _score = self._eval(hand)
        self.assertEqual(cat, FOUR_OF_A_KIND)
        self.assertEqual(name, "Four of a Kind")

    def test_full_house(self):
        hand = [["K","S"],["K","H"],["K","D"],["5","C"],["5","S"]]
        cat, name, _score = self._eval(hand)
        self.assertEqual(cat, FULL_HOUSE)
        self.assertEqual(name, "Full House")

    def test_flush(self):
        hand = [["A","C"],["10","C"],["7","C"],["4","C"],["2","C"]]
        cat, name, _score = self._eval(hand)
        self.assertEqual(cat, FLUSH)
        self.assertEqual(name, "Flush")

    def test_straight_high(self):
        hand = [["A","S"],["K","H"],["Q","D"],["J","C"],["10","S"]]
        cat, name, score = self._eval(hand)
        self.assertEqual(cat, STRAIGHT)
        self.assertEqual(score[1], 14)  # Ace-high straight

    def test_straight_middle(self):
        hand = [["8","S"],["7","H"],["6","D"],["5","C"],["4","S"]]
        cat, name, score = self._eval(hand)
        self.assertEqual(cat, STRAIGHT)
        self.assertEqual(score[1], 8)

    def test_wheel_straight(self):
        # A-2-3-4-5, low straight, high card = 5
        hand = [["A","S"],["2","H"],["3","D"],["4","C"],["5","S"]]
        cat, name, score = self._eval(hand)
        self.assertEqual(cat, STRAIGHT)
        self.assertEqual(name, "Straight")
        self.assertEqual(score[1], 5)

    def test_three_of_a_kind(self):
        hand = [["Q","S"],["Q","H"],["Q","D"],["7","C"],["2","S"]]
        cat, name, _score = self._eval(hand)
        self.assertEqual(cat, THREE_OF_A_KIND)
        self.assertEqual(name, "Three of a Kind")

    def test_two_pair(self):
        hand = [["J","S"],["J","H"],["8","D"],["8","C"],["A","S"]]
        cat, name, _score = self._eval(hand)
        self.assertEqual(cat, TWO_PAIR)
        self.assertEqual(name, "Two Pair")

    def test_pair(self):
        hand = [["9","S"],["9","H"],["K","D"],["7","C"],["2","S"]]
        cat, name, _score = self._eval(hand)
        self.assertEqual(cat, PAIR)
        self.assertEqual(name, "Pair")

    def test_high_card(self):
        hand = [["A","S"],["K","H"],["Q","D"],["J","C"],["9","S"]]
        cat, name, _score = self._eval(hand)
        self.assertEqual(cat, HIGH_CARD)
        self.assertEqual(name, "High Card")

    # --- tiebreakers ---

    def test_pair_tiebreaker_pair_rank(self):
        """Higher pair beats lower pair."""
        aces = [["A","S"],["A","H"],["K","D"],["Q","C"],["J","S"]]
        kings = [["K","S"],["K","H"],["A","D"],["Q","C"],["J","S"]]
        self.assertEqual(compare(aces, kings), 1)

    def test_pair_tiebreaker_kicker(self):
        """Same pair rank — kicker decides."""
        pairK_Ak = [["K","S"],["K","H"],["A","D"],["9","C"],["2","S"]]
        pairK_Qk = [["K","S"],["K","H"],["Q","D"],["9","C"],["2","S"]]
        self.assertEqual(compare(pairK_Ak, pairK_Qk), 1)

    def test_two_pair_tiebreaker(self):
        """Higher top pair wins; then lower pair; then kicker."""
        aak = [["A","S"],["A","H"],["K","D"],["K","C"],["2","S"]]
        aaq = [["A","S"],["A","H"],["Q","D"],["Q","C"],["K","S"]]
        self.assertEqual(compare(aak, aaq), 1)

    def test_full_house_tiebreaker(self):
        """Full house: trips rank dominates."""
        kkk_aa = [["K","S"],["K","H"],["K","D"],["A","C"],["A","S"]]
        qqq_aa = [["Q","S"],["Q","H"],["Q","D"],["A","C"],["A","S"]]
        self.assertEqual(compare(kkk_aa, qqq_aa), 1)

    def test_flush_tiebreaker(self):
        """Flush: compare high cards in order."""
        f1 = [["A","S"],["K","S"],["Q","S"],["J","S"],["9","S"]]  # AKQJ9
        f2 = [["A","S"],["K","S"],["Q","S"],["J","S"],["8","S"]]  # AKQJ8
        self.assertEqual(compare(f1, f2), 1)

    def test_straight_vs_flush(self):
        """Flush beats straight."""
        s = [["9","S"],["8","H"],["7","D"],["6","C"],["5","S"]]
        f = [["A","C"],["10","C"],["7","C"],["4","C"],["2","C"]]
        self.assertEqual(compare(f, s), 1)

    def test_straight_not_flush(self):
        """Mixed-suit straight is not a flush."""
        hand = [["9","S"],["8","H"],["7","D"],["6","C"],["5","S"]]
        cat, _, _ = self._eval(hand)
        self.assertEqual(cat, STRAIGHT)

    def test_royal_beats_straight_flush(self):
        rf = [["A","S"],["K","S"],["Q","S"],["J","S"],["10","S"]]
        sf = [["K","H"],["Q","H"],["J","H"],["10","H"],["9","H"]]
        self.assertEqual(compare(rf, sf), 1)

    def test_quads_tiebreaker(self):
        """Four 2s lose to four 3s."""
        fours_2 = [["2","S"],["2","H"],["2","D"],["2","C"],["A","S"]]
        fours_3 = [["3","S"],["3","H"],["3","D"],["3","C"],["2","S"]]
        self.assertEqual(compare(fours_3, fours_2), 1)

    def test_tie_returns_zero(self):
        a = [["A","S"],["K","H"],["Q","D"],["J","C"],["9","S"]]
        b = [["A","H"],["K","D"],["Q","C"],["J","S"],["9","H"]]
        self.assertEqual(compare(a, b), 0)

    def test_wheel_vs_six_high_straight(self):
        """Wheel (A-2-3-4-5, high=5) loses to 2-3-4-5-6 (high=6)."""
        wheel = [["A","S"],["2","H"],["3","D"],["4","C"],["5","S"]]
        six_high = [["2","S"],["3","H"],["4","D"],["5","C"],["6","S"]]
        self.assertEqual(compare(six_high, wheel), 1)


# ---------------------------------------------------------------------------
# Integration tests
# ---------------------------------------------------------------------------

@tagged("post_install", "-at_install", "casino", "casino_poker")
class TestPokerRound(TransactionCase):
    """Round lifecycle tests with a stacked deck."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.user = cls.env["res.users"].create(
            {"name": "Poker Player", "login": "poker_player"}
        )
        cls.Round = cls.env["casino.poker.round"].with_user(cls.user)
        cls.wallet = cls.env["casino.wallet"].with_user(cls.user)._wallet()

    def _stack(self, cards):
        """
        Return a list that, when popped from the end, yields cards in order.
        deal() pops 5 for player, then 5 for dealer.
        draw() pops replacements for non-held player cards, then dealer replacements.
        """
        return list(reversed(cards))

    # --- happy-path: deal ---

    def test_deal_debits_stake(self):
        start = self.wallet.balance
        # Provide 10 cards so deal can pop player(5) + dealer(5)
        deck = self._stack([
            ["2","S"],["3","H"],["4","D"],["5","C"],["7","S"],  # player
            ["2","H"],["3","D"],["4","C"],["5","S"],["7","H"],  # dealer
        ])
        with patch(
            "odoo.addons.casino_poker.models.casino_poker.fresh_deck",
            return_value=deck,
        ):
            res = self.Round.deal(100)
        self.assertEqual(res["status"], "draw")
        self.assertEqual(len(res["player"]), 5)
        self.wallet.invalidate_recordset()
        self.assertEqual(self.wallet.balance, start - 100)

    def test_draw_win_credits_payout(self):
        """
        Force a royal flush for the player, high-card for the dealer.
        Dealer will discard all five (no pair) and draw from remaining deck.
        Player holds all five.
        Royal flush pay table: 100x -> payout = 100 * 100 = 10000.
        """
        start = self.wallet.balance
        # Player gets royal flush first 5 cards; dealer gets junk next 5.
        # Dealer has no pair -> will draw 5 more; supply those too.
        deck = self._stack([
            # Player hand (dealt first, 5 cards)
            ["A","S"],["K","S"],["Q","S"],["J","S"],["10","S"],
            # Dealer hand (5 cards, no pair)
            ["2","H"],["4","D"],["6","C"],["8","S"],["10","H"],
            # Dealer replacements (5 cards - dealer discards all)
            ["3","H"],["5","D"],["7","C"],["9","S"],["J","H"],
        ])
        with patch(
            "odoo.addons.casino_poker.models.casino_poker.fresh_deck",
            return_value=deck,
        ):
            res = self.Round.deal(100)

        self.assertEqual(res["status"], "draw")
        self.assertEqual(res["player_rank"], "Royal Flush")

        # Hold all five
        res2 = self.Round.draw(res["round_id"], [True, True, True, True, True])
        self.assertEqual(res2["status"], "done")
        self.assertEqual(res2["outcome"], "win")
        self.assertEqual(res2["payout"], 10000)  # 100 * 100x
        self.wallet.invalidate_recordset()
        self.assertEqual(self.wallet.balance, start - 100 + 10000)

    def test_draw_lose_credits_nothing(self):
        """
        Force player to have high card, dealer has a pair.
        Player discards all 5; dealer stands pat.
        """
        start = self.wallet.balance
        deck = self._stack([
            # Player hand: high card only (2,4,6,8,J mixed suits)
            ["2","S"],["4","H"],["6","D"],["8","C"],["J","S"],
            # Dealer: pair of Aces
            ["A","S"],["A","H"],["K","D"],["Q","C"],["J","H"],
            # Player replacements (discards all 5)
            ["3","S"],["5","H"],["7","D"],["9","C"],["2","H"],
        ])
        with patch(
            "odoo.addons.casino_poker.models.casino_poker.fresh_deck",
            return_value=deck,
        ):
            res = self.Round.deal(50)

        # Player discards all; replacements still give a lousy hand
        res2 = self.Round.draw(res["round_id"], [False, False, False, False, False])
        self.assertEqual(res2["status"], "done")
        self.assertEqual(res2["outcome"], "lose")
        self.assertEqual(res2["payout"], 0)
        self.wallet.invalidate_recordset()
        self.assertEqual(self.wallet.balance, start - 50)

    def test_draw_push_returns_stake(self):
        """
        Force a tie: both hands are identical category (pair of Kings with same kickers).
        Player holds all five, dealer stands pat (has a pair).
        """
        start = self.wallet.balance
        deck = self._stack([
            # Player hand: pair of Kings with A,Q,J kickers
            ["K","S"],["K","H"],["A","D"],["Q","C"],["J","S"],
            # Dealer hand: identical rank structure (pair of Kings, A,Q,J)
            ["K","D"],["K","C"],["A","S"],["Q","H"],["J","D"],
        ])
        with patch(
            "odoo.addons.casino_poker.models.casino_poker.fresh_deck",
            return_value=deck,
        ):
            res = self.Round.deal(200)

        res2 = self.Round.draw(res["round_id"], [True, True, True, True, True])
        self.assertEqual(res2["status"], "done")
        self.assertEqual(res2["outcome"], "push")
        self.assertEqual(res2["payout"], 200)  # stake returned
        self.wallet.invalidate_recordset()
        self.assertEqual(self.wallet.balance, start)  # net zero

    # --- error cases ---

    def test_deal_requires_funds(self):
        with self.assertRaises(UserError):
            self.Round.deal(self.wallet.balance + 1)

    def test_bet_must_be_positive(self):
        with self.assertRaises(ValidationError):
            self.Round.deal(0)

    def test_bet_zero_raises(self):
        with self.assertRaises(ValidationError):
            self.Round.deal(-10)

    def test_not_your_game(self):
        other = self.env["res.users"].create(
            {"name": "Intruder", "login": "poker_intruder"}
        )
        deck = self._stack([
            ["2","S"],["3","H"],["4","D"],["5","C"],["7","S"],
            ["2","H"],["3","D"],["4","C"],["5","S"],["7","H"],
        ])
        with patch(
            "odoo.addons.casino_poker.models.casino_poker.fresh_deck",
            return_value=deck,
        ):
            res = self.Round.deal(50)

        with self.assertRaises(UserError):
            self.env["casino.poker.round"].with_user(other).draw(
                res["round_id"], [True, True, True, True, True]
            )

    def test_draw_twice_raises(self):
        """Cannot draw a second time on a finished round."""
        deck = self._stack([
            ["A","S"],["K","S"],["Q","S"],["J","S"],["10","S"],
            ["2","H"],["4","D"],["6","C"],["8","S"],["10","H"],
            ["3","H"],["5","D"],["7","C"],["9","S"],["J","H"],
        ])
        with patch(
            "odoo.addons.casino_poker.models.casino_poker.fresh_deck",
            return_value=deck,
        ):
            res = self.Round.deal(25)

        self.Round.draw(res["round_id"], [True, True, True, True, True])
        with self.assertRaises(UserError):
            self.Round.draw(res["round_id"], [True, True, True, True, True])

    def test_holds_must_be_5(self):
        deck = self._stack([
            ["2","S"],["3","H"],["4","D"],["5","C"],["7","S"],
            ["2","H"],["3","D"],["4","C"],["5","S"],["7","H"],
        ])
        with patch(
            "odoo.addons.casino_poker.models.casino_poker.fresh_deck",
            return_value=deck,
        ):
            res = self.Round.deal(10)

        with self.assertRaises(ValidationError):
            self.Round.draw(res["round_id"], [True, True])
