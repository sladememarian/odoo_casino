/** @odoo-module **/
import { registry } from "@web/core/registry";

/**
 * End-to-end smoke tour for Hokm: open the table, bet, deal, call trump,
 * and play one legal card. Deterministic — it never plays to game end and
 * never depends on who wins.
 */
registry.category("web_tour.tours").add("casino_hokm_tour", {
    steps: () => [
        {
            content: "Open the Hokm table",
            trigger: ".o_casino .cas-game-card:contains(Hokm)",
            run: "click",
        },
        {
            content: "Place a chip on the stake",
            trigger: ".cas-hokm .cas-chip-btn:not([disabled])",
            run: "click",
        },
        {
            content: "Deal",
            trigger: ".cas-hokm .cas-hokm-deal-btn:not([disabled])",
            run: "click",
        },
        {
            content: "Trump phase: first cards shown",
            trigger: ".cas-hokm .cas-hokm-trump-hand .cas-card",
        },
        {
            content: "Call a trump suit",
            trigger: ".cas-hokm .cas-hokm-suit-btn:not([disabled])",
            run: "click",
        },
        {
            content: "Play phase: your hand is dealt",
            trigger: ".cas-hokm .cas-hokm-player-hand .cas-card",
        },
        {
            content: "Play a legal card",
            trigger: ".cas-hokm .cas-hokm-player-hand .cas-hokm-card-wrap:not(.cas-hokm-card--illegal)",
            run: "click",
        },
        {
            content: "Round progressed (still your hand or finished)",
            trigger: ".cas-hokm .cas-hokm-player-hand, .cas-hokm .cas-result",
        },
    ],
});
