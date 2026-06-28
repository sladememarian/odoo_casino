# -*- coding: utf-8 -*-
{
    "name": "Casino — Roulette",
    "version": "18.0.1.0.0",
    "category": "Games",
    "summary": "Server-authoritative European single-zero Roulette table.",
    "author": "Casino Suite",
    "license": "LGPL-3",
    "depends": ["casino_base"],
    "data": [
        "security/ir.model.access.csv",
    ],
    "assets": {
        "web.assets_backend": [
            "casino_roulette/static/src/**/*.js",
            "casino_roulette/static/src/**/*.xml",
            "casino_roulette/static/src/**/*.scss",
        ],
        "web.assets_tests": [
            "casino_roulette/static/tests/**/*.js",
        ],
    },
    "installable": True,
}
