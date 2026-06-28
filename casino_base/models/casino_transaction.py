# -*- coding: utf-8 -*-
from odoo import api, fields, models


class CasinoTransaction(models.Model):
    _name = "casino.transaction"
    _description = "Casino Chip Transaction"
    _order = "id desc"

    wallet_id = fields.Many2one(
        "casino.wallet", required=True, ondelete="cascade", index=True
    )
    user_id = fields.Many2one(related="wallet_id.user_id", store=True, index=True)
    kind = fields.Selection(
        [
            ("bet", "Bet"),
            ("win", "Win"),
            ("bonus", "Daily Bonus"),
            ("buyin", "Buy-in / Top-up"),
            ("adjust", "Adjustment"),
        ],
        required=True,
        default="bet",
    )
    game = fields.Char(help="Technical code of the game, e.g. 'blackjack'.")
    amount = fields.Integer(
        required=True, help="Signed chip delta: negative for bets, positive for wins."
    )
    balance_after = fields.Integer(help="Wallet balance right after this transaction.")
    note = fields.Char()

    def name_get(self):
        labels = dict(self._fields["kind"].selection)
        res = []
        for tx in self:
            sign = "+" if tx.amount >= 0 else ""
            res.append((tx.id, f"{labels.get(tx.kind, tx.kind)} {sign}{tx.amount}"))
        return res
