/** @odoo-module **/

/** Format a chip amount with thousands separators, e.g. 25000 -> "25,000". */
export function formatChips(n) {
    const v = Math.round(Number(n) || 0);
    return v.toLocaleString("en-US");
}

/** Standard 52-card deck building blocks (shared by card games). */
export const RANKS = ["A", "2", "3", "4", "5", "6", "7", "8", "9", "10", "J", "Q", "K"];
export const SUITS = ["S", "H", "D", "C"];
