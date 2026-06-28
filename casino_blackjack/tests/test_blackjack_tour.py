# -*- coding: utf-8 -*-
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "casino", "casino_blackjack", "casino_tour")
class TestBlackjackTour(HttpCase):
    def test_blackjack_tour(self):
        self.start_tour(
            "/web#action=casino_base.action_casino_lobby",
            "casino_blackjack_tour",
            login="admin",
        )
