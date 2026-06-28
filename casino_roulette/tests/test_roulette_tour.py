# -*- coding: utf-8 -*-
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "casino", "casino_roulette", "casino_tour")
class TestRouletteTour(HttpCase):
    def test_roulette_tour(self):
        self.start_tour(
            "/web#action=casino_base.action_casino_lobby",
            "casino_roulette_tour",
            login="admin",
        )
