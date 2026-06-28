/** @odoo-module **/
import { registry } from "@web/core/registry";

/**
 * Registry of casino games shown in the lobby.
 *
 * Each game module registers an entry:
 *   import { casinoGames } from "@casino_base/game_registry";
 *   casinoGames.add("blackjack", {
 *       id: "blackjack",
 *       name: "Blackjack",
 *       tagline: "Beat the dealer to 21",
 *       icon: "🂡",                       // emoji or short label
 *       accent: "#1f7a4d",               // card accent colour
 *       sequence: 10,                     // lobby ordering
 *       Component: BlackjackGame,         // OWL component, props: { api, goLobby }
 *   });
 *
 * The `api` prop is the casino service (see services/casino_service.js):
 *   api.state            -> reactive { balance, history, leaderboard, ... }
 *   api.refresh()        -> reload wallet state
 *   api.claimBonus()
 *   api.play(model, method, args)  -> RPC a server round, auto-refreshes balance
 *   api.notify(message, opts)
 */
export const casinoGames = registry.category("casino_games");
