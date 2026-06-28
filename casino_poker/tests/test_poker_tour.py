# -*- coding: utf-8 -*-
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "casino", "casino_poker", "casino_tour")
class TestPokerTour(HttpCase):
    def test_poker_tour(self):
        self.start_tour(
            "/web#action=casino_base.action_casino_lobby",
            "casino_poker_tour",
            login="admin",
        )
