/** @odoo-module **/
import { Component, useState } from "@odoo/owl";
import { casinoGames } from "@casino_base/game_registry";
import { formatChips } from "@casino_base/common/utils";

// ---------------------------------------------------------------------------
// Chip denominations
// ---------------------------------------------------------------------------
export const CHIPS = [
    { v: 10,  c: "#2e7d32" },
    { v: 25,  c: "#1565c0" },
    { v: 50,  c: "#6a1b9a" },
    { v: 100, c: "#37474f" },
    { v: 500, c: "#c8141c" },
];

// ---------------------------------------------------------------------------
// European wheel layout (numbers in wheel order, for display only)
// ---------------------------------------------------------------------------
export const WHEEL_ORDER = [
    0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10,
    5, 24, 16, 33, 1, 20, 14, 31, 9, 22, 18, 29, 7, 28, 12, 35, 3, 26,
];

// Red numbers per European roulette rules
const REDS = new Set([1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36]);

export function numberColor(n) {
    if (n === 0) return "green";
    return REDS.has(n) ? "red" : "black";
}

// ---------------------------------------------------------------------------
// Bet board layout helpers
// ---------------------------------------------------------------------------

// Numbers 1-36 in the standard 3-column roulette grid (row-major, 3 cols):
// The layout reads left-to-right as columns 1,2,3 and rows 1..12 top-to-bottom.
// Standard physical board: col1 = 1,4,7,...,34  col2 = 2,5,8,...,35  col3 = 3,6,9,...,36
// We render 12 rows × 3 cols → numbers[row][col] = (row)*3 + (col+1)
export function buildNumberGrid() {
    // Returns array of 12 rows, each with 3 numbers.
    const rows = [];
    for (let r = 0; r < 12; r++) {
        rows.push([r * 3 + 1, r * 3 + 2, r * 3 + 3]);
    }
    return rows;
}

// Column numbers (for payout logic mirroring server)
export const COLUMN_NUMBERS = {
    1: new Set([1, 4, 7, 10, 13, 16, 19, 22, 25, 28, 31, 34]),
    2: new Set([2, 5, 8, 11, 14, 17, 20, 23, 26, 29, 32, 35]),
    3: new Set([3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 33, 36]),
};

export const DOZEN_NUMBERS = {
    1: new Set([1,2,3,4,5,6,7,8,9,10,11,12]),
    2: new Set([13,14,15,16,17,18,19,20,21,22,23,24]),
    3: new Set([25,26,27,28,29,30,31,32,33,34,35,36]),
};

// ---------------------------------------------------------------------------
// Main component
// ---------------------------------------------------------------------------
export class RouletteGame extends Component {
    static template = "casino_roulette.Game";
    static props = { api: Object, goLobby: Function };

    setup() {
        this.api = this.props.api;
        this.formatChips = formatChips;
        this.chips = CHIPS;
        this.numberGrid = buildNumberGrid();

        // bets: Map of betKey → { type, value, amount }
        // betKey is a string like "straight-7", "red", "dozen-2", etc.
        this.state = useState({
            // key → amount (chips on each bet cell)
            bets: {},
            selectedChip: CHIPS[0].v,
            spinning: false,
            result: null,       // server result dict or null
            wheelAngle: 0,      // CSS rotation angle for wheel animation
            ballAngle: 0,       // ball angle (opposite direction)
            showResult: false,
            lastBets: null,     // for re-bet
        });
    }

    // -----------------------------------------------------------------------
    // Derived state
    // -----------------------------------------------------------------------
    get balance() {
        return this.api.state.balance;
    }

    get totalBet() {
        return Object.values(this.state.bets).reduce((s, b) => s + b.amount, 0);
    }

    get canSpin() {
        return (
            this.totalBet > 0 &&
            this.totalBet <= this.balance &&
            !this.state.spinning &&
            !this.api.state.busy
        );
    }

    get resultClass() {
        const r = this.state.result;
        if (!r) return "";
        if (r.net > 0) return "cas-result--win";
        if (r.net === 0) return "cas-result--push";
        return "cas-result--lose";
    }

    get resultTitle() {
        const r = this.state.result;
        if (!r) return "";
        if (r.net > 0) return "YOU WIN!";
        if (r.net === 0) return "NO WIN";
        return "NO LUCK";
    }

    get resultSub() {
        const r = this.state.result;
        if (!r) return "";
        if (r.net > 0) return `+${formatChips(r.net)} chips`;
        if (r.net === 0) return "Bet returned";
        return `-${formatChips(-r.net)} chips`;
    }

    get winningColor() {
        const r = this.state.result;
        return r ? r.color : "";
    }

    get winningNumber() {
        const r = this.state.result;
        return r !== null ? r.number : null;
    }

    // -----------------------------------------------------------------------
    // Chip & bet interaction
    // -----------------------------------------------------------------------
    selectChip(v) {
        this.state.selectedChip = v;
    }

    _betKey(type, value) {
        return value !== null && value !== undefined ? `${type}-${value}` : type;
    }

    placeBet(type, value = null) {
        if (this.state.spinning || this.state.showResult) return;
        const chip = this.state.selectedChip;
        if (this.totalBet + chip > this.balance) {
            this.api.notify("Not enough chips for that bet.", { type: "warning" });
            return;
        }
        const key = this._betKey(type, value);
        const existing = this.state.bets[key];
        if (existing) {
            this.state.bets[key] = { type, value, amount: existing.amount + chip };
        } else {
            this.state.bets[key] = { type, value, amount: chip };
        }
    }

    getBetAmount(type, value = null) {
        const key = this._betKey(type, value);
        return this.state.bets[key] ? this.state.bets[key].amount : 0;
    }

    clearBets() {
        if (this.state.spinning) return;
        this.state.bets = {};
        this.state.showResult = false;
        this.state.result = null;
    }

    reBet() {
        if (!this.state.lastBets || this.state.spinning) return;
        // Check affordability
        const total = Object.values(this.state.lastBets).reduce((s, b) => s + b.amount, 0);
        if (total > this.balance) {
            this.api.notify("Not enough chips to re-bet.", { type: "warning" });
            return;
        }
        this.state.bets = { ...this.state.lastBets };
        this.state.showResult = false;
        this.state.result = null;
    }

    // -----------------------------------------------------------------------
    // Spin
    // -----------------------------------------------------------------------
    async spin() {
        if (!this.canSpin) return;

        // Save bets for re-bet
        this.state.lastBets = { ...this.state.bets };
        this.state.spinning = true;
        this.state.showResult = false;
        this.state.result = null;

        // Animate the wheel — spin it a random extra amount so it never
        // looks the same twice. The ball goes in the opposite direction.
        const spinDeg = 1440 + Math.floor(Math.random() * 720);
        this.state.wheelAngle = (this.state.wheelAngle + spinDeg) % 36000;
        this.state.ballAngle  = (this.state.ballAngle  - spinDeg * 1.3) % 36000;

        const betsPayload = Object.values(this.state.bets).map(b => ({
            type: b.type,
            value: b.value !== undefined ? b.value : null,
            amount: b.amount,
        }));

        try {
            const r = await this.api.play("casino.roulette", "play", [betsPayload]);
            // Wait for animation to finish (1.8 s)
            await new Promise(res => setTimeout(res, 1800));
            this.state.result = r;
            this.state.showResult = true;
            this.state.bets = {};
        } catch (_e) {
            // api.play already surfaces a dialog; just reset
        } finally {
            this.state.spinning = false;
        }
    }

    spinAgain() {
        this.state.showResult = false;
        this.state.result = null;
    }

    // -----------------------------------------------------------------------
    // Helpers for template
    // -----------------------------------------------------------------------
    numberColorClass(n) {
        return `rl-cell--${numberColor(n)}`;
    }

    isWinner(n) {
        return this.state.result && this.state.result.number === n;
    }

    chipStyle(chip) {
        return `--c: ${chip.c};`;
    }
}

casinoGames.add("roulette", {
    id: "roulette",
    name: "Roulette",
    tagline: "Spin the wheel, beat the odds",
    icon: "🎡",
    accent: "#9b1c2e",
    sequence: 20,
    Component: RouletteGame,
});
