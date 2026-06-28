# -*- coding: utf-8 -*-
{
    "name": "Casino — Blackjack",
    "version": "18.0.1.0.0",
    "category": "Games",
    "summary": "Server-authoritative single-player Blackjack table.",
    "author": "Casino Suite",
    "license": "LGPL-3",
    "depends": ["casino_base"],
    "data": [
        "security/ir.model.access.csv",
        "security/blackjack_security.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "casino_blackjack/static/src/**/*.js",
            "casino_blackjack/static/src/**/*.xml",
            "casino_blackjack/static/src/**/*.scss",
        ],
        "web.assets_tests": [
            "casino_blackjack/static/tests/**/*.js",
        ],
    },
    "installable": True,
}
