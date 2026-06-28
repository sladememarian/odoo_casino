# -*- coding: utf-8 -*-
from odoo.tests import HttpCase, tagged


@tagged("post_install", "-at_install", "casino", "casino_hokm", "casino_tour")
class TestHokmTour(HttpCase):
    def test_hokm_tour(self):
        self.start_tour(
            "/web#action=casino_base.action_casino_lobby",
            "casino_hokm_tour",
            login="admin",
        )
