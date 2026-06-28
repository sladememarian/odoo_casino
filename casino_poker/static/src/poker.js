/** @odoo-module **/
import { Component, useState } from "@odoo/owl";
import { PlayingCard } from "@casino_base/common/card";
import { casinoGames } from "@casino_base/game_registry";
import { formatChips } from "@casino_base/common/utils";

export const CHIPS = [
    { v: 10,  c: "#2e7d32" },
    { v: 25,  c: "#1565c0" },
    { v: 50,  c: "#6a1b9a" },
    { v: 100, c: "#37474f" },
    { v: 500, c: "#c8141c" },
];

export class PokerGame extends Component {
    static template = "casino_poker.Game";
    static components = { PlayingCard };
    static props = { api: Object, goLobby: Function };

    setup() {
        this.api = this.props.api;
        this.formatChips = formatChips;
        this.chips = CHIPS;
        this.state = useState({
            stake: 0,
            round: null,
            // holds[i] = true means player wants to keep card i
            holds: [false, false, false, false, false],
            phase: "bet",   // bet | draw | result
            busy: false,
        });
    }

    get balance() {
        return this.api.state.balance;
    }

    get canDeal() {
        return (
            this.state.stake > 0 &&
            this.state.stake <= this.balance &&
            !this.state.busy
        );
    }

    get canDraw() {
        return this.state.phase === "draw" && !this.state.busy;
    }

    // ------------------------------------------------------------------
    // Bet phase
    // ------------------------------------------------------------------
    addChip(v) {
        if (this.state.phase !== "bet") return;
        if (this.state.stake + v > this.balance) {
            this.api.notify("Not enough chips for that.", { type: "warning" });
            return;
        }
        this.state.stake += v;
    }

    clearStake() {
        if (this.state.phase === "bet") this.state.stake = 0;
    }

    async deal() {
        if (!this.canDeal) return;
        this.state.busy = true;
        try {
            const r = await this.api.play(
                "casino.poker.round", "deal", [this.state.stake]
            );
            this._apply(r);
        } finally {
            this.state.busy = false;
        }
    }

    // ------------------------------------------------------------------
    // Draw phase
    // ------------------------------------------------------------------
    toggleHold(idx) {
        if (this.state.phase !== "draw") return;
        const holds = [...this.state.holds];
        holds[idx] = !holds[idx];
        this.state.holds = holds;
    }

    async draw() {
        if (!this.canDraw) return;
        this.state.busy = true;
        try {
            const r = await this.api.play(
                "casino.poker.round", "draw",
                [this.state.round.round_id, this.state.holds]
            );
            this._apply(r);
        } finally {
            this.state.busy = false;
        }
    }

    // ------------------------------------------------------------------
    // Shared
    // ------------------------------------------------------------------
    _apply(r) {
        this.state.round = r;
        if (r.status === "done") {
            this.state.phase = "result";
        } else {
            this.state.phase = "draw";
            this.state.holds = [false, false, false, false, false];
        }
    }

    newRound() {
        this.state.phase = "bet";
        this.state.round = null;
        this.state.holds = [false, false, false, false, false];
        this.state.stake = 0;
    }

    // ------------------------------------------------------------------
    // Result helpers
    // ------------------------------------------------------------------
    get resultClass() {
        const o = this.state.round && this.state.round.outcome;
        if (o === "win") return "cas-result--win";
        if (o === "push") return "cas-result--push";
        return "cas-result--lose";
    }

    get resultTitle() {
        const o = this.state.round && this.state.round.outcome;
        return { win: "YOU WIN", push: "PUSH", lose: "DEALER WINS" }[o] || "";
    }

    get resultSub() {
        const r = this.state.round;
        if (!r) return "";
        const net = r.payout - r.bet;
        if (net > 0) return `+${formatChips(net)} chips`;
        if (net === 0) return "Bet returned";
        return `-${formatChips(-net)} chips`;
    }
}

casinoGames.add("poker", {
    id: "poker",
    name: "Five-Card Draw",
    tagline: "Draw, bluff the house, win big",
    icon: "🃏",
    accent: "#274b8f",
    sequence: 40,
    Component: PokerGame,
});
