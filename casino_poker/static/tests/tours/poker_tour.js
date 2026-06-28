/** @odoo-module **/
import { registry } from "@web/core/registry";

/**
 * End-to-end smoke tour: open Five-Card Draw from the lobby, place a bet,
 * deal, toggle a hold on the first card, click Draw, and confirm the result
 * overlay appears.  Deterministic — never checks who won.
 */
registry.category("web_tour.tours").add("casino_poker_tour", {
    steps: () => [
        {
            content: "Open the Five-Card Draw table",
            trigger: ".o_casino .cas-game-card:contains(Five-Card Draw)",
            run: "click",
        },
        {
            content: "Place a chip on the stake",
            trigger: ".cas-poker .cas-chip-btn:not([disabled])",
            run: "click",
        },
        {
            content: "Deal the hand",
            trigger: ".cas-poker .cas-poker-deal:not([disabled])",
            run: "click",
        },
        {
            content: "Cards have been dealt — player hand visible",
            trigger: ".cas-poker .cas-hand .cas-card",
        },
        {
            content: "Toggle hold on the first player card",
            trigger: ".cas-poker .cas-poker-card-wrap.is-clickable:first-child",
            run: "click",
        },
        {
            content: "Draw button is available",
            trigger: ".cas-poker .cas-actions button:not([disabled])",
            run: "click",
        },
        {
            content: "Result overlay is shown",
            trigger: ".cas-poker .cas-result",
        },
    ],
});
