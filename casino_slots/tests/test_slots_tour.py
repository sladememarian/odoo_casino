# -*- coding: utf-8 -*-
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "casino", "casino_slots", "casino_tour")
class TestSlotsTour(HttpCase):
    def test_slots_tour(self):
        self.start_tour(
            "/web#action=casino_base.action_casino_lobby",
            "casino_slots_tour",
            login="admin",
        )
