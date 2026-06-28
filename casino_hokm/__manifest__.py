# -*- coding: utf-8 -*-
{
    "name": "Casino — Hokm",
    "version": "18.0.1.0.0",
    "category": "Games",
    "summary": "Server-authoritative Hokm (Court Piece) trick-taking card game.",
    "author": "Casino Suite",
    "license": "LGPL-3",
    "depends": ["casino_base"],
    "data": [
        "security/ir.model.access.csv",
        "security/hokm_security.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "casino_hokm/static/src/**/*.js",
            "casino_hokm/static/src/**/*.xml",
            "casino_hokm/static/src/**/*.scss",
        ],
        "web.assets_tests": [
            "casino_hokm/static/tests/**/*.js",
        ],
    },
    "installable": True,
}
