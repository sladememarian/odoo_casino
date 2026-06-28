# -*- coding: utf-8 -*-
{
    "name": "Casino — Mega Slot",
    "version": "18.0.1.0.0",
    "category": "Games",
    "summary": "Server-authoritative 5-reel slot machine with configurable paylines.",
    "author": "Casino Suite",
    "license": "LGPL-3",
    "depends": ["casino_base"],
    "data": [
        "security/ir.model.access.csv",
    ],
    "assets": {
        "web.assets_backend": [
            "casino_slots/static/src/**/*.js",
            "casino_slots/static/src/**/*.xml",
            "casino_slots/static/src/**/*.scss",
        ],
        "web.assets_tests": [
            "casino_slots/static/tests/**/*.js",
        ],
    },
    "installable": True,
}
