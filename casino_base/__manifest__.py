# -*- coding: utf-8 -*-
{
    "name": "Casino — Base",
    "version": "18.0.1.0.0",
    "category": "Games",
    "summary": "Play-money casino: chip wallet, transactions, leaderboard and the game lobby.",
    "description": """
Casino Base
===========
Foundation for the casino games suite:

* Per-user play-money **chip wallet** (no real money).
* Full **transaction ledger** (bets, wins, bonuses, buy-ins).
* **Daily free-chips bonus** and a **leaderboard**.
* A polished OWL **lobby** (Apps menu → 🎰 Casino) into which each game module
  plugs itself via the ``casino_games`` registry.
* Server-authoritative wallet API so game outcomes can't be tampered with from
  the browser.

Install a game module (casino_blackjack, casino_roulette, casino_slots,
casino_poker, casino_hokm) to add tables to the lobby.
    """,
    "author": "Casino Suite",
    "website": "https://example.com",
    "license": "LGPL-3",
    "depends": ["base", "web", "mail"],
    "data": [
        "security/casino_security.xml",
        "security/ir.model.access.csv",
        "data/casino_data.xml",
        "views/casino_wallet_views.xml",
        "views/casino_menus.xml",
    ],
    "demo": [
        "demo/casino_demo.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "casino_base/static/src/casino.scss",
            "casino_base/static/src/game_registry.js",
            "casino_base/static/src/services/casino_service.js",
            "casino_base/static/src/common/**/*.js",
            "casino_base/static/src/common/**/*.xml",
            "casino_base/static/src/common/**/*.scss",
            "casino_base/static/src/lobby/**/*.js",
            "casino_base/static/src/lobby/**/*.xml",
            "casino_base/static/src/lobby/**/*.scss",
        ],
        "web.assets_tests": [
            "casino_base/static/tests/tours/**/*.js",
        ],
    },
    "application": True,
    "installable": True,
}
