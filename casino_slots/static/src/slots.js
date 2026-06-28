/** @odoo-module **/
import { Component, useState } from "@odoo/owl";
import { casinoGames } from "@casino_base/game_registry";
import { formatChips } from "@casino_base/common/utils";

// Chip denominations (value + CSS colour)
export const CHIPS = [
    { v: 10,  c: "#2e7d32" },
    { v: 25,  c: "#1565c0" },
    { v: 50,  c: "#6a1b9a" },
    { v: 100, c: "#37474f" },
    { v: 500, c: "#c8141c" },
];

// How many lines the server uses (kept in sync with the Python constant)
const NUM_LINES = 5;

// Symbols used for the idle / placeholder reel display
const IDLE_SYMBOLS = ["🍒", "🍋", "🔔", "⭐", "💎", "7️⃣"];

export class SlotsGame extends Component {
    static template = "casino_slots.Game";
    static props = { api: Object, goLobby: Function };

    setup() {
        this.api = this.props.api;
        this.formatChips = formatChips;
        this.chips = CHIPS;
        this.numLines = NUM_LINES;

        this.state = useState({
            stake: 0,
            // 3×5 grid of symbol strings; null = show idle placeholders
            grid: null,
            // winning line descriptors returned by the server
            lines: [],
            // set of "row-col" strings for O(1) winning-cell lookup
            winCells: new Set(),
            phase: "idle",   // idle | spinning | result
            busy: false,
            lastPayout: 0,
            lastNet: 0,
            showFlash: false,
        });
    }

    // ------------------------------------------------------------------ //
    // Computed props
    // ------------------------------------------------------------------ //
    get balance() {
        return this.api.state.balance;
    }

    get canSpin() {
        return (
            this.state.stake > 0 &&
            this.state.stake <= this.balance &&
            !this.state.busy &&
            this.state.phase !== "spinning"
        );
    }

    get maxBet() {
        // round down to nearest multiple of NUM_LINES so line_bet stays integer
        return Math.floor(this.balance / NUM_LINES) * NUM_LINES;
    }

    // ------------------------------------------------------------------ //
    // Bet bar actions
    // ------------------------------------------------------------------ //
    addChip(v) {
        if (this.state.busy) return;
        if (this.state.stake + v > this.balance) {
            this.api.notify("Not enough chips for that.", { type: "warning" });
            return;
        }
        this.state.stake += v;
        // reset result so adding chips clears the overlay
        if (this.state.phase === "result") {
            this.state.phase = "idle";
        }
    }

    clearStake() {
        if (!this.state.busy) {
            this.state.stake = 0;
            if (this.state.phase === "result") {
                this.state.phase = "idle";
            }
        }
    }

    setMaxBet() {
        if (this.state.busy) return;
        this.state.stake = this.maxBet;
        if (this.state.phase === "result") {
            this.state.phase = "idle";
        }
    }

    // ------------------------------------------------------------------ //
    // Spin
    // ------------------------------------------------------------------ //
    async spin() {
        if (!this.canSpin) return;
        this.state.busy = true;
        this.state.phase = "spinning";
        this.state.grid = null;
        this.state.lines = [];
        this.state.winCells = new Set();
        this.state.showFlash = false;

        try {
            const r = await this.api.play("casino.slots", "play", [this.state.stake]);
            // Wait for the CSS spin animation before showing the result.
            // The animation is 1.8 s total (reels stagger 0.3 s each × 5 = 1.5 s + 0.3 s settle).
            await new Promise(resolve => setTimeout(resolve, 1850));
            this._applyResult(r);
        } catch (_e) {
            this.state.phase = "idle";
        } finally {
            this.state.busy = false;
        }
    }

    _applyResult(r) {
        this.state.grid = r.grid;
        this.state.lines = r.lines;
        this.state.lastPayout = r.payout;
        this.state.lastNet = r.net;

        // Build a Set of winning "row-col" keys for cell highlighting
        const winSet = new Set();
        for (const line of r.lines) {
            // The server sends line index; reconstruct cells from the payline
            // definition we replicate here for highlight purposes.
            const paylines = [
                [[0,0],[0,1],[0,2],[0,3],[0,4]],
                [[1,0],[1,1],[1,2],[1,3],[1,4]],
                [[2,0],[2,1],[2,2],[2,3],[2,4]],
                [[0,0],[1,1],[2,2],[1,3],[0,4]],
                [[2,0],[1,1],[0,2],[1,3],[2,4]],
            ];
            const cells = paylines[line.line];
            // Only highlight the winning run (first `count` cells from left)
            for (let i = 0; i < line.count; i++) {
                winSet.add(`${cells[i][0]}-${cells[i][1]}`);
            }
        }
        this.state.winCells = winSet;
        this.state.phase = "result";

        if (r.net > 0) {
            this.state.showFlash = true;
            setTimeout(() => { this.state.showFlash = false; }, 1200);
        }
    }

    // ------------------------------------------------------------------ //
    // Template helpers
    // ------------------------------------------------------------------ //
    /** Symbol displayed in a cell during the idle / placeholder state */
    idleSymbol(row, col) {
        return IDLE_SYMBOLS[(row * 5 + col) % IDLE_SYMBOLS.length];
    }

    /** Is this cell part of a winning combination? */
    isWinCell(row, col) {
        return this.state.winCells.has(`${row}-${col}`);
    }

    get resultClass() {
        return this.state.lastNet > 0 ? "cas-result--win" : "cas-result--lose";
    }

    get resultTitle() {
        if (this.state.lastNet > 0) return "YOU WIN!";
        if (this.state.lines.length > 0) return "WIN!";
        return "NO WIN";
    }

    get resultSub() {
        const net = this.state.lastNet;
        if (net > 0) return `+${formatChips(net)} chips`;
        return `-${formatChips(-net)} chips`;
    }

    get winDescription() {
        if (!this.state.lines.length) return "";
        return this.state.lines
            .map(l => `${l.symbol} ×${l.count} → ${formatChips(l.payout)}`)
            .join("  ·  ");
    }

    newSpin() {
        this.state.phase = "idle";
        this.state.grid = null;
        this.state.lines = [];
        this.state.winCells = new Set();
        this.state.showFlash = false;
    }
}

casinoGames.add("slots", {
    id: "slots",
    name: "Mega Slot",
    tagline: "Spin 5 reels, chase the jackpot",
    icon: "🎰",
    accent: "#c79a2e",
    sequence: 30,
    Component: SlotsGame,
});
