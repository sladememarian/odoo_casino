# -*- coding: utf-8 -*-
from odoo import fields, models


class ResUsers(models.Model):
    _inherit = "res.users"

    casino_wallet_id = fields.One2many("casino.wallet", "user_id")
