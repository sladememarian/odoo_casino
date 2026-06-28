# -*- coding: utf-8 -*-
{
    "name": "Casino — Five-Card Draw",
    "version": "18.0.1.0.0",
    "category": "Games",
    "summary": "Server-authoritative single-player Five-Card Draw Poker table.",
    "author": "Casino Suite",
    "license": "LGPL-3",
    "depends": ["casino_base"],
    "data": [
        "security/ir.model.access.csv",
        "security/poker_security.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "casino_poker/static/src/**/*.js",
            "casino_poker/static/src/**/*.xml",
            "casino_poker/static/src/**/*.scss",
        ],
        "web.assets_tests": [
            "casino_poker/static/tests/**/*.js",
        ],
    },
    "installable": True,
}
