# 🎰 Odoo Royale — Casino Games Suite

A play-money casino built as a set of Odoo 18 modules. A polished OWL single-page
**lobby** (Apps menu → **🎰 Casino**) hosts five fully-playable, server-authoritative
games. No real money — every account gets virtual chips.

> Drop this folder on your Odoo addons path (the parent stack mounts it at
> `/mnt/custom-addons`). With the auto-sync mechanism enabled, the modules install
> and update themselves on every `docker compose up` — no manual "Activate" clicks.

## Modules

| Module | Game | Notes |
|---|---|---|
| **casino_base** | — | Chip wallet, transaction ledger, daily bonus, leaderboard, the OWL lobby, the shared game toolkit (cards, chips, table styling) and the server-authoritative wallet API. **Every game depends on this.** |
| **casino_blackjack** | Blackjack | Hit / Stand / Double, dealer stands on 17, Blackjack pays 3:2. |
| **casino_roulette** | Roulette | European single-zero. Straight, red/black, odd/even, low/high, dozens, columns. |
| **casino_slots** | Mega Slot | 5×3 reels, weighted symbols, multiple paylines, animated reel stops. |
| **casino_poker** | Five-Card Draw | Draw poker vs the house with a full hand-rank evaluator and a rank-based pay table. |
| **casino_hokm** | Hokm | Persian trick-taking game — you + a bot partner vs two bots, trump calling, legal-move enforcement, first team to 7 tricks. |

## Design

- **Server-authoritative.** All randomness and outcomes are computed on the server
  (`casino.<game>` models). The browser only renders; it can't influence results.
  Wallet mutations go through underscore-prefixed methods that are **not reachable
  over RPC**, so balances can't be tampered with from the client.
- **Pluggable lobby.** Each game registers itself into the `casino_games` JS registry
  (`@casino_base/game_registry`) and receives a small `api` object
  (`@casino_base/services/casino_service`) exposing the reactive chip balance and a
  `play(model, method, args)` RPC helper. Adding a game = adding a module; the lobby
  needs no changes.
- **Shared UI toolkit** in `casino_base/static/src/common/`: a reusable `PlayingCard`
  component and a felt-table / bet-bar / result-banner SCSS kit so every game looks
  consistent.

## Economy

- New players start with **1,000 chips** (`casino.starting_chips`).
- **Daily bonus** of **500 chips** (`casino.daily_bonus`), once every 24h.
- Full transaction history per wallet; leaderboard ranks everyone by balance.
- Tune via **Settings → Technical → System Parameters** (`casino.*`).

## Install

```bash
# from the repo root (parent of this folder)
bash setup.sh                     # builds + runs the stack; casino auto-installs
# then open http://localhost:8079  ->  Apps  ->  🎰 Casino
```

Manual (any Odoo 18 with this folder on the addons path):

```bash
odoo -d <db> -i casino_base,casino_blackjack,casino_roulette,casino_slots,casino_poker,casino_hokm
```

Demo logins (when demo data is loaded): `alice/alice`, `bob/bob`, `carol/carol`,
plus the standard `admin/admin`.

## Tests

```bash
bash ../scripts/run_tests.sh      # Python unit tests + JS browser tours, on a throwaway DB
```

Each module ships:
- **Python unit tests** for the pure game logic (hand values, payouts, trick winners…)
  and wallet integration (debit/credit, insufficient funds, ownership guards).
- A **JS tour** (real browser e2e) that opens the game from the lobby and plays a round.

## License

LGPL-3. Play money only — this is a game, not a gambling service.
