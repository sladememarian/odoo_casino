# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "casino", "casino_base")
class TestCasinoWallet(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Wallet = cls.env["casino.wallet"]
        cls.player = cls.env["res.users"].create({
            "name": "Test Player", "login": "test_player",
        })
        cls.Wallet_as_player = cls.Wallet.with_user(cls.player)

    def _wallet(self):
        return self.Wallet_as_player._wallet()

    def test_01_wallet_autocreate_starting_chips(self):
        wallet = self._wallet()
        self.assertEqual(wallet.user_id, self.player)
        self.assertEqual(wallet.balance, self.Wallet._starting_chips())

    def test_02_one_wallet_per_user(self):
        w1 = self._wallet()
        w2 = self._wallet()
        self.assertEqual(w1, w2, "A second call must reuse the same wallet")

    def test_03_debit_credit_math(self):
        wallet = self._wallet()
        start = wallet.balance
        wallet._debit(100, game="unit")
        self.assertEqual(wallet.balance, start - 100)
        wallet._credit(250, game="unit")
        self.assertEqual(wallet.balance, start - 100 + 250)

    def test_04_debit_insufficient_funds(self):
        wallet = self._wallet()
        with self.assertRaises(UserError):
            wallet._debit(wallet.balance + 1, game="unit")

    def test_05_debit_must_be_positive(self):
        wallet = self._wallet()
        with self.assertRaises(ValidationError):
            wallet._debit(0, game="unit")

    def test_06_play_round_win(self):
        wallet = self._wallet()
        start = wallet.balance
        res = wallet.with_user(self.player)._play_round(bet=100, payout=200, game="unit")
        self.assertEqual(res["net"], 100)
        self.assertEqual(res["balance"], start + 100)

    def test_07_play_round_loss(self):
        wallet = self._wallet()
        start = wallet.balance
        res = self.Wallet_as_player._play_round(bet=100, payout=0, game="unit")
        self.assertEqual(res["net"], -100)
        self.assertEqual(res["balance"], start - 100)

    def test_08_transactions_recorded(self):
        wallet = self._wallet()
        before = len(wallet.transaction_ids)
        self.Wallet_as_player._play_round(bet=50, payout=100, game="unit")
        wallet.invalidate_recordset()
        # one 'bet' + one 'win'
        self.assertEqual(len(wallet.transaction_ids), before + 2)

    def test_09_daily_bonus_and_cooldown(self):
        wallet = self._wallet()
        wallet.last_bonus_date = False
        self.assertTrue(wallet._can_claim_bonus())
        r1 = self.Wallet_as_player.claim_daily_bonus()
        self.assertTrue(r1["claimed"])
        # immediately again -> blocked
        r2 = self.Wallet_as_player.claim_daily_bonus()
        self.assertFalse(r2["claimed"])
        # simulate 25h ago -> claimable again
        wallet.last_bonus_date = fields.Datetime.now() - timedelta(hours=25)
        self.assertTrue(wallet._can_claim_bonus())

    def test_10_get_state_shape(self):
        self._wallet()
        state = self.Wallet_as_player.get_state()
        for key in ("balance", "can_claim_bonus", "bonus_amount", "history", "leaderboard"):
            self.assertIn(key, state)
