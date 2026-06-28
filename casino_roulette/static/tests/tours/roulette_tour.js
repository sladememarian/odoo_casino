/** @odoo-module **/
import { registry } from "@web/core/registry";

/**
 * End-to-end smoke tour: open Roulette from the lobby, select a chip,
 * place a bet on a number cell, spin, and confirm the result overlay appears.
 * Deterministic: never asserts on which number won.
 */
registry.category("web_tour.tours").add("casino_roulette_tour", {
    steps: () => [
        {
            content: "Open the Roulette table",
            trigger: ".o_casino .cas-game-card:contains(Roulette)",
            run: "click",
        },
        {
            content: "Select a chip denomination",
            trigger: ".cas-roulette .cas-chip-btn:not([disabled])",
            run: "click",
        },
        {
            content: "Place a bet on number 17",
            trigger: ".cas-roulette .rl-cell.rl-cell--red:nth-child(6)",
            run: "click",
        },
        {
            content: "Spin button is enabled",
            trigger: ".cas-roulette .rl-spin-btn:not([disabled])",
            run: "click",
        },
        {
            content: "Result overlay appears after the spin",
            trigger: ".cas-roulette .cas-result",
        },
    ],
});
