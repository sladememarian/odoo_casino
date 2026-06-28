/** @odoo-module **/
import { registry } from "@web/core/registry";

/**
 * End-to-end smoke tour: open Blackjack from the lobby, place a bet, deal,
 * and confirm a real round was dealt (cards rendered, table live or resolved).
 * Deterministic: it never depends on a specific card outcome.
 */
registry.category("web_tour.tours").add("casino_blackjack_tour", {
    steps: () => [
        {
            content: "Open the Blackjack table",
            trigger: ".o_casino .cas-game-card:contains(Blackjack)",
            run: "click",
        },
        {
            content: "Place a chip on the stake",
            trigger: ".cas-blackjack .cas-chip-btn:not([disabled])",
            run: "click",
        },
        {
            content: "Deal the hand",
            trigger: ".cas-blackjack .cas-bj-deal:not([disabled])",
            run: "click",
        },
        {
            content: "Cards have been dealt",
            trigger: ".cas-blackjack .cas-table .cas-card",
        },
        {
            content: "Round is live (player can act) or already resolved",
            trigger: ".cas-blackjack .cas-actions button, .cas-blackjack .cas-result",
        },
    ],
});
