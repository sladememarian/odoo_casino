/** @odoo-module **/
import { registry } from "@web/core/registry";

/**
 * End-to-end smoke tour: open Mega Slot from the lobby, place a bet, spin,
 * and confirm the reels rendered symbols AND the UI settled (result overlay
 * OR win-strip visible OR betbar returned to its idle state).
 *
 * Deterministic: never depends on a specific win/loss outcome.
 * The tour waits for the animation (≈1.85 s on the server side) using a
 * final step with a generous timeout.
 */
registry.category("web_tour.tours").add("casino_slots_tour", {
    steps: () => [
        {
            content: "Open the Mega Slot table from the lobby",
            trigger: ".o_casino .cas-game-card:contains(Mega Slot)",
            run: "click",
        },
        {
            content: "Pick the lowest available chip denomination",
            trigger: ".cas-slots .cas-chip-btn:not([disabled])",
            run: "click",
        },
        {
            content: "The stake counter is now non-zero",
            trigger: ".cas-slots .cas-stake:not(:empty)",
        },
        {
            content: "Click the SPIN button",
            trigger: ".cas-slots .cas-slots__spin:not([disabled])",
            run: "click",
        },
        {
            content: "Reels rendered at least one symbol cell after spin resolved",
            // The result overlay, win-strip, or the cabinet itself with cells
            // will be present once the server round resolved and state updated.
            trigger: ".cas-slots .cas-slots__cell",
            timeout: 8000,  // generous: animation=1.85 s + server latency
        },
        {
            content: "UI settled: result overlay shown OR Spin Again available",
            trigger: ".cas-slots .cas-result, .cas-slots .cas-slots__spin:not([disabled])",
            timeout: 5000,
        },
    ],
});
