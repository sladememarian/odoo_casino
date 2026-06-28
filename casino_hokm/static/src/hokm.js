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

const SUIT_LABEL = { S: "♠", H: "♥", D: "♦", C: "♣" };
const SUIT_CALL  = [
    { suit: "S", label: "♠ Spades",   color: "#222" },
    { suit: "H", label: "♥ Hearts",   color: "#c8141c" },
    { suit: "D", label: "♦ Diamonds", color: "#c8141c" },
    { suit: "C", label: "♣ Clubs",    color: "#222" },
];

/** Seat labels relative to the human (seat 0). */
const SEAT_LABEL = ["You", "Left", "Partner", "Right"];

export class HokmGame extends Component {
    static template = "casino_hokm.Game";
    static components = { PlayingCard };
    static props = { api: Object, goLobby: Function };

    setup() {
        this.api = this.props.api;
        this.formatChips = formatChips;
        this.chips = CHIPS;
        this.suitCalls = SUIT_CALL;
        this.suitLabel = SUIT_LABEL;
        this.seatLabel = SEAT_LABEL;

        this.state = useState({
            stake: 0,
            round: null,
            phase: "bet",   // bet | trump | play | result
            busy: false,
        });
    }

    // ---- reactive helpers ------------------------------------------------

    get balance() { return this.api.state.balance; }

    get canDeal() {
        return this.state.stake > 0
            && this.state.stake <= this.balance
            && !this.state.busy;
    }

    // ---- bet phase -------------------------------------------------------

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
            const r = await this.api.play("casino.hokm.round", "start", [this.state.stake]);
            this._apply(r);
        } finally {
            this.state.busy = false;
        }
    }

    // ---- trump phase -----------------------------------------------------

    async callTrump(suit) {
        if (this.state.busy || !this.state.round) return;
        this.state.busy = true;
        try {
            const r = await this.api.play(
                "casino.hokm.round", "call_trump",
                [this.state.round.round_id, suit],
            );
            this._apply(r);
        } finally {
            this.state.busy = false;
        }
    }

    // ---- play phase ------------------------------------------------------

    isLegal(card) {
        const legal = (this.state.round && this.state.round.legal) || [];
        return legal.some(c => c.rank === card.rank && c.suit === card.suit);
    }

    async playCard(card) {
        const r = this.state.round;
        if (!r || this.state.busy || r.turn !== 0 || r.status !== "play") return;
        if (!this.isLegal(card)) {
            this.api.notify("You must follow suit if you can.", { type: "warning" });
            return;
        }
        this.state.busy = true;
        try {
            const res = await this.api.play(
                "casino.hokm.round", "play_card",
                [r.round_id, { rank: card.rank, suit: card.suit }],
            );
            this._apply(res);
        } finally {
            this.state.busy = false;
        }
    }

    // ---- state sync ------------------------------------------------------

    _apply(r) {
        this.state.round = r;
        if (r.status === "done") {
            this.state.phase = "result";
        } else if (r.status === "trump") {
            this.state.phase = "trump";
        } else {
            this.state.phase = "play";
        }
    }

    newRound() {
        this.state.phase = "bet";
        this.state.round = null;
        this.state.stake = 0;
    }

    // ---- result helpers --------------------------------------------------

    get resultClass() {
        const o = this.state.round && this.state.round.outcome;
        if (o === "win" || o === "kot") return "cas-result--win";
        return "cas-result--lose";
    }

    get resultTitle() {
        const o = this.state.round && this.state.round.outcome;
        if (o === "kot") return "KOT! SWEEP!";
        if (o === "win") return "YOU WIN!";
        return "YOU LOSE";
    }

    get resultSub() {
        const r = this.state.round;
        if (!r) return "";
        const net = r.payout - r.bet;
        const tricks = r.tricks || [0, 0];
        const score = `${tricks[0]}-${tricks[1]}`;
        if (net > 0) return `+${formatChips(net)} chips · Tricks ${score}`;
        return `-${formatChips(r.bet)} chips · Tricks ${score}`;
    }

    // ---- trick / table helpers ------------------------------------------

    get trickCards() {
        const r = this.state.round;
        if (!r || !r.trick) return [null, null, null, null];
        return r.trick;
    }

    get myHand() {
        const r = this.state.round;
        return r ? (r.hand || []) : [];
    }

    get trumpDisplay() {
        const r = this.state.round;
        if (!r || !r.trump) return "";
        return SUIT_LABEL[r.trump] || r.trump;
    }

    get tricks() {
        const r = this.state.round;
        return r ? (r.tricks || [0, 0]) : [0, 0];
    }

    get isMyTurn() {
        const r = this.state.round;
        return r && r.status === "play" && r.turn === 0;
    }
}

casinoGames.add("hokm", {
    id: "hokm",
    name: "Hokm",
    tagline: "Call trump, win 7 tricks with your partner",
    icon: "👑",
    accent: "#6a2da8",
    sequence: 50,
    Component: HokmGame,
});
