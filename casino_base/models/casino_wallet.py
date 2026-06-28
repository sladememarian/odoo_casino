# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError
from odoo.tools.translate import _

# Defaults (overridable via ir.config_parameter)
DEFAULT_STARTING_CHIPS = 1000
DEFAULT_DAILY_BONUS = 500
DAILY_BONUS_COOLDOWN_H = 24


class CasinoWallet(models.Model):
    _name = "casino.wallet"
    _description = "Casino Chip Wallet"
    _order = "balance desc"
    _rec_name = "user_id"
    _sql_constraints = [
        ("user_uniq", "unique(user_id)", "A user can only have one casino wallet."),
    ]

    user_id = fields.Many2one(
        "res.users", required=True, ondelete="cascade", index=True,
        default=lambda self: self.env.user,
    )
    balance = fields.Integer(default=DEFAULT_STARTING_CHIPS)
    last_bonus_date = fields.Datetime()
    transaction_ids = fields.One2many("casino.transaction", "wallet_id")
    total_wagered = fields.Integer(compute="_compute_stats", store=False)
    total_won = fields.Integer(compute="_compute_stats", store=False)

    def _compute_stats(self):
        for wallet in self:
            txns = wallet.transaction_ids
            wallet.total_wagered = -sum(t.amount for t in txns if t.kind == "bet")
            wallet.total_won = sum(t.amount for t in txns if t.kind == "win")

    # ------------------------------------------------------------------
    # Config helpers
    # ------------------------------------------------------------------
    @api.model
    def _cfg_int(self, key, default):
        val = self.env["ir.config_parameter"].sudo().get_param(key)
        try:
            return int(val) if val not in (None, False, "") else default
        except (TypeError, ValueError):
            return default

    @api.model
    def _starting_chips(self):
        return self._cfg_int("casino.starting_chips", DEFAULT_STARTING_CHIPS)

    @api.model
    def _daily_bonus(self):
        return self._cfg_int("casino.daily_bonus", DEFAULT_DAILY_BONUS)

    # ------------------------------------------------------------------
    # Wallet resolution
    # ------------------------------------------------------------------
    @api.model
    def _wallet(self):
        """Return (sudo) the wallet for the current user, creating it on first use."""
        user = self.env.user
        wallet = self.sudo().search([("user_id", "=", user.id)], limit=1)
        if not wallet:
            wallet = self.sudo().create({
                "user_id": user.id,
                "balance": self._starting_chips(),
            })
        return wallet

    # ------------------------------------------------------------------
    # Public RPC API (callable from the OWL front-end)
    # ------------------------------------------------------------------
    @api.model
    def get_state(self):
        """Everything the lobby needs in a single round-trip."""
        wallet = self._wallet()
        history = [
            {
                "id": t.id,
                "kind": t.kind,
                "game": t.game or "",
                "amount": t.amount,
                "balance_after": t.balance_after,
                "date": fields.Datetime.to_string(t.create_date),
            }
            for t in wallet.transaction_ids[:25]
        ]
        leaderboard = [
            {
                "name": w.user_id.name,
                "balance": w.balance,
                "is_me": w.user_id.id == self.env.user.id,
            }
            for w in self.sudo().search([], order="balance desc", limit=10)
        ]
        return {
            "balance": wallet.balance,
            "can_claim_bonus": wallet._can_claim_bonus(),
            "bonus_amount": self._daily_bonus(),
            "history": history,
            "leaderboard": leaderboard,
        }

    @api.model
    def claim_daily_bonus(self):
        wallet = self._wallet()
        if not wallet._can_claim_bonus():
            return {"claimed": False, "balance": wallet.balance,
                    "message": _("Daily bonus already claimed. Come back later!")}
        amount = self._daily_bonus()
        wallet._credit(amount, kind="bonus", game="bonus", note=_("Daily bonus"))
        wallet.sudo().last_bonus_date = fields.Datetime.now()
        return {"claimed": True, "balance": wallet.balance, "amount": amount}

    # ------------------------------------------------------------------
    # Internal (underscore-prefixed -> NOT reachable via RPC).
    # Game modules call these from their own server-side play() methods.
    # ------------------------------------------------------------------
    def _can_claim_bonus(self):
        self.ensure_one()
        if not self.last_bonus_date:
            return True
        delta = fields.Datetime.now() - self.last_bonus_date
        return delta.total_seconds() >= DAILY_BONUS_COOLDOWN_H * 3600

    def _credit(self, amount, kind="win", game=False, note=False):
        """Add `amount` chips (amount may be 0). amount must be >= 0."""
        self.ensure_one()
        amount = int(amount)
        if amount < 0:
            raise ValidationError(_("Credit amount cannot be negative."))
        w = self.sudo()
        w.balance += amount
        self.env["casino.transaction"].sudo().create({
            "wallet_id": w.id, "kind": kind, "game": game or False,
            "amount": amount, "balance_after": w.balance, "note": note or False,
        })
        return w.balance

    def _debit(self, amount, kind="bet", game=False, note=False):
        """Remove `amount` chips. Raises if insufficient funds."""
        self.ensure_one()
        amount = int(amount)
        if amount <= 0:
            raise ValidationError(_("Bet must be a positive number of chips."))
        w = self.sudo()
        if w.balance < amount:
            raise UserError(_("Not enough chips: you have %(have)s, need %(need)s.",
                              have=w.balance, need=amount))
        w.balance -= amount
        self.env["casino.transaction"].sudo().create({
            "wallet_id": w.id, "kind": kind, "game": game or False,
            "amount": -amount, "balance_after": w.balance, "note": note or False,
        })
        return w.balance

    def _play_round(self, bet, payout, game, note=False):
        """Atomic settle of one round for the CURRENT user's wallet.

        `bet`    -> chips removed up front (must be > 0, <= balance).
        `payout` -> chips returned (0 on a loss; includes the stake on a win,
                    i.e. payout=bet*2 means "doubled your money").
        Returns a dict the front-end can use directly.
        """
        wallet = self._wallet()
        bet = int(bet)
        payout = max(0, int(payout))
        wallet._debit(bet, kind="bet", game=game, note=note)
        if payout > 0:
            wallet._credit(payout, kind="win", game=game, note=note)
        return {
            "bet": bet,
            "payout": payout,
            "net": payout - bet,
            "balance": wallet.balance,
        }
