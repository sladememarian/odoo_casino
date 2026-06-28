/** @odoo-module **/
import { Component, useState, onWillStart } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { casinoGames } from "@casino_base/game_registry";
import { formatChips } from "@casino_base/common/utils";

/**
 * The casino lobby = the client action mounted by the "🎰 Casino" menu.
 * It owns the wallet top-bar and swaps in a game component when one is picked.
 */
export class CasinoLobby extends Component {
    static template = "casino_base.Lobby";
    static props = ["*"];

    setup() {
        this.casino = useService("casino");
        this.state = useState({ view: "lobby", currentGameId: null });
        this.formatChips = formatChips;
        onWillStart(() => this.casino.refresh());
    }

    get games() {
        return casinoGames
            .getEntries()
            .map(([, g]) => g)
            .sort((a, b) => (a.sequence || 50) - (b.sequence || 50));
    }

    get currentGame() {
        return this.games.find((g) => g.id === this.state.currentGameId) || null;
    }

    get gameProps() {
        return { api: this.casino, goLobby: () => this.goLobby() };
    }

    openGame(id) {
        this.state.currentGameId = id;
        this.state.view = "game";
    }

    goLobby() {
        this.state.view = "lobby";
        this.state.currentGameId = null;
        this.casino.refresh();
    }

    async onClaimBonus() {
        await this.casino.claimBonus();
    }

    kindLabel(kind) {
        return {
            bet: "Bet", win: "Win", bonus: "Bonus", buyin: "Top-up", adjust: "Adjust",
        }[kind] || kind;
    }
}

registry.category("actions").add("casino.lobby", CasinoLobby);
