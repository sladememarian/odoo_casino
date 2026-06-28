/** @odoo-module **/
import { registry } from "@web/core/registry";
import { reactive } from "@odoo/owl";

/**
 * Central casino service: holds the reactive wallet state and wraps all RPC.
 * Game components receive this object as their `api` prop, so the chip balance
 * stays in sync everywhere automatically.
 */
export const casinoService = {
    dependencies: ["orm", "notification"],
    start(env, { orm, notification }) {
        const state = reactive({
            balance: 0,
            history: [],
            leaderboard: [],
            canClaimBonus: false,
            bonusAmount: 0,
            loaded: false,
            busy: false,
        });

        async function refresh() {
            const s = await orm.call("casino.wallet", "get_state", []);
            state.balance = s.balance;
            state.history = s.history;
            state.leaderboard = s.leaderboard;
            state.canClaimBonus = s.can_claim_bonus;
            state.bonusAmount = s.bonus_amount;
            state.loaded = true;
            return s;
        }

        async function claimBonus() {
            const r = await orm.call("casino.wallet", "claim_daily_bonus", []);
            await refresh();
            if (r.claimed) {
                notification.add(`Daily bonus: +${r.amount} chips!`, { type: "success" });
            } else {
                notification.add(r.message || "Bonus not available yet.", { type: "warning" });
            }
            return r;
        }

        /**
         * Run a server-authoritative game round. The server computes the
         * outcome and updates the wallet; we just refresh and surface errors.
         */
        async function play(model, method, args = []) {
            state.busy = true;
            try {
                const result = await orm.call(model, method, args);
                await refresh();
                return result;
            } catch (e) {
                // ORM service already shows a dialog for server errors; rethrow
                // so the game component can stop its animation.
                throw e;
            } finally {
                state.busy = false;
            }
        }

        function notify(message, opts = {}) {
            notification.add(message, opts);
        }

        return { state, refresh, claimBonus, play, notify, orm };
    },
};

registry.category("services").add("casino", casinoService);
