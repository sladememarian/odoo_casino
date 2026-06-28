/** @odoo-module **/
import { Component, useState } from "@odoo/owl";
import { PlayingCard } from "@casino_base/common/card";
import { casinoGames } from "@casino_base/game_registry";
import { formatChips } from "@casino_base/common/utils";

export const CHIPS = [
    { v: 10, c: "#2e7d32" },
    { v: 25, c: "#1565c0" },
    { v: 50, c: "#6a1b9a" },
    { v: 100, c: "#37474f" },
    { v: 500, c: "#c8141c" },
];

export class BlackjackGame extends Component {
    static template = "casino_blackjack.Game";
    static components = { PlayingCard };
    static props = { api: Object, goLobby: Function };

    setup() {
        this.api = this.props.api;
        this.formatChips = formatChips;
        this.chips = CHIPS;
        this.state = useState({
            stake: 0,
            round: null,
            phase: "bet", // bet | playing | result
            busy: false,
        });
    }

    get balance() {
        return this.api.state.balance;
    }
    get canDeal() {
        return this.state.stake > 0 && this.state.stake <= this.balance && !this.state.busy;
    }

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
            const r = await this.api.play("casino.blackjack.round", "deal", [this.state.stake]);
            this._apply(r);
        } finally {
            this.state.busy = false;
        }
    }

    async action(method) {
        if (!this.state.round || this.state.busy) return;
        this.state.busy = true;
        try {
            const r = await this.api.play("casino.blackjack.round", method, [this.state.round.round_id]);
            this._apply(r);
        } finally {
            this.state.busy = false;
        }
    }

    _apply(r) {
        this.state.round = r;
        this.state.phase = r.status === "done" ? "result" : "playing";
    }

    newRound() {
        this.state.phase = "bet";
        this.state.round = null;
    }

    // ----- result helpers --------------------------------------------------
    get isBust() {
        return this.state.round && this.state.round.player_total > 21;
    }
    get resultClass() {
        const o = this.state.round && this.state.round.outcome;
        if (o === "win" || o === "blackjack") return "cas-result--win";
        if (o === "push") return "cas-result--push";
        return "cas-result--lose";
    }
    get resultTitle() {
        const o = this.state.round && this.state.round.outcome;
        if (this.isBust) return "BUST";
        return { win: "YOU WIN", blackjack: "BLACKJACK!", push: "PUSH", lose: "DEALER WINS" }[o] || "";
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

casinoGames.add("blackjack", {
    id: "blackjack",
    name: "Blackjack",
    tagline: "Beat the dealer to 21",
    icon: "🂡",
    accent: "#1f7a4d",
    sequence: 10,
    Component: BlackjackGame,
});
