# Suivi d'avancement

## 2026-02-08

### Complété
- [x] Création du `.gitignore` — adapté à la stack Python/Telethon
- [x] Création de la structure `docs/` — discovery.md, research.md, plan.md, progress.md
- [x] Phase de Discovery — 21 questions, toutes réponses consignées, décisions fondatrices documentées
- [x] Analyse complète du JSON Telegram — 131 749 messages, 4 formats de signaux identifiés, structure de linking validée
- [x] Research : Hyperliquid — INADAPTÉ (15-25% couverture des paires du canal). Alternatives identifiées : Bybit, OKX, dYdX
- [x] Research : Parser Telegram — Architecture hybride détection + regex + Pydantic. Modèles, patterns, pipeline, tests documentés
- [x] Research : Backtest Engine — Custom event-driven recommandé. Signal-based pur (Option A). Schéma SQLite, métriques, visualisation Plotly documentés

- [x] Rédaction du plan directeur dans `docs/plan.md` — 4 phases, 17 tâches, structure projet, décisions techniques, risques, critères de succès

## 2026-02-13

### Complété
- [x] Setup projet — pyproject.toml, venv, dépendances (pydantic, plotly, pandas, pytest), structure src/
- [x] Phase 1 — Parser Telegram COMPLET :
  - [x] Tâche 1.1 — Modèles Pydantic (`src/models/signals.py`) : TradingSignal, TPUpdate, SLUpdate, RiskLevel
  - [x] Tâche 1.2 — Détecteur (`src/parser/detector.py`) : type message + version signal
  - [x] Tâche 1.3 — Extracteur regex (`src/parser/extractor.py`) : V1→V4 + TP/SL updates
  - [x] Tâche 1.4 — Pipeline (`src/parser/pipeline.py`) : JSON → detect → extract → validate → SQLite
  - [x] Tâche 1.5 — Stockage SQLite (`src/storage/`) : schema + repository
  - [x] Tâche 1.6 — Tests : 27 tests unitaires + 1 test intégration sur result.json
- [x] Audit qualité parser + corrections :
  - Fix regex PAIR_PATTERN pour caractères Unicode (币安人生USDT)
  - Fix RISK_LEVEL pour accepter "Medium" (🟡)
  - Fix STOP_LOSS_PATTERN pour prix négatifs
  - Résultat final : **0 erreurs**, 39 890 signaux, 79 746 TP, 9 393 SL
- [x] Phase 2 — Backtest Engine COMPLET :
  - [x] Tâche 2.1 — Configuration (`src/config.py`) : BacktestConfig dataclass
  - [x] Tâche 2.2 — Position (`src/backtest/position.py`) : TP progressifs, PnL partiel, SL, abandoned
  - [x] Tâche 2.3 — Portfolio (`src/backtest/portfolio.py`) : capital dynamique, equity curve, doublons
  - [x] Tâche 2.4 — Moteur event-driven (`src/backtest/engine.py`) : timeline chronologique, edge cases
  - [x] Tâche 2.5 — Tests : 55 tests (27 parser + 28 backtest), tous passent
- [x] Premier run backtest (config conservative, 1% alloc, dupes=ignore) :
  - 637 positions ouvertes / 39 890 signaux (35 208 ignorés doublons, 3 997 capital insuffisant)
  - Win rate : 69.1% | ROI : +1.92% sur 26 mois
  - Exit reasons : TP4=71, TP3=107, TP2=178, TP1=84, SL=101, ABANDONED=96
  - Max 465 positions simultanées → capital très dilué
  - Temps d'exécution : 0.8s
- [x] Bug fix critique : timeout abandoned appliqué **pendant** le backtest (pas seulement à la fin)
  - Positions expirées après 30j libèrent paires + capital → beaucoup plus de trades ouverts
- [x] Phase 3 — Analyse & Visualisation COMPLET :
  - [x] Tâche 3.1 — Métriques (`src/analysis/metrics.py`) : 30+ métriques (win rate, Sharpe, drawdown, CAGR, pairs, monthly…)
  - [x] Tâche 3.2 — Dashboards Plotly (`src/analysis/visualizer.py`) : 3 dashboards HTML (overview, trades, risk)
  - [x] Tâche 3.3 — Validation Daily Results (`src/analysis/daily_validation.py`) : parser + comparaison
  - [x] Tâche 3.4 — Tests : 65 tests, tous passent
- [x] Résultats backtest FINAL (1% alloc, dupes=ignore, timeout=30j) :
  - **11 716 positions** ouvertes (vs 637 avant fix) sur 39 890 signaux
  - **Win rate : 74.2%** | **Profit factor : 2.37** | **Expectancy : +0.41 USDT/trade**
  - **ROI : +47.80%** sur 26 mois | **CAGR : +20.16%**
  - TP4=1789, TP3=2242, TP2=3197, TP1=1469, SL=2732, ABANDONED=287
  - Max drawdown : 1.20% | Sharpe : 4.79 | Sortino : 9.47
  - Max win streak : 115 | Max loss streak : 40
  - 27 mois consécutifs profitables (sauf avr 2024 : -72 USDT)
  - Temps d'exécution : 4.6s
  - 3 dashboards HTML générés dans `data/output/`
- [x] Validation Daily Results :
  - 90 Daily Results parsés | Win rate canal : 82.0% (vs notre 74.2%)
  - Écart explicable : notre backtest ignore les doublons (28 126 signaux filtrés)

## 2026-02-16

### Complété — Calibration réaliste du backtest
- [x] **Intégration des frais de trading** :
  - Ajout `trading_fee_pct` dans Config, Position, Portfolio
  - Frais appliqués sur le notionnel à l'entrée ET sortie (proportionnel à la portion fermée)
  - Frais sur abandoned aussi (PnL brut=0 mais frais existent)
  - 4 tests fees ajoutés, 69 tests passent
  - Résultat : à 0.06% taker → ROI passe de +47.8% à +42.5% (-5.3pp), reste très profitable

- [x] **Contrainte de slots (max_open_positions)** :
  - Logique déjà existante dans le code, activée et testée
  - Script `compare_constraints.py` : Unlimited/50/20/10/5 slots
  - Constat : avec 10 slots et 1% alloc → ROI chute à 4.7% (cash drag massif : 90% du capital dort)

- [x] **Slot-Based Sizing** :
  - Script `compare_slot_sizing.py` : 7 scénarios alloc/slots
  - Le Sniper (5 slots, 20%) bat le baseline illimité : +43.8% vs +42.5%
  - Concentration du capital = solution au cash drag

- [x] **3 Profils sécurisés (80% capital à risque)** :
  - Script `compare_profiles.py` sur 4 niveaux de capital ($1k/$3k/$5k/$10k)
  - **A: Sniper** (5 slots, 16%) → ROI +38.0%, CAGR +16.3%, MaxDD 4.11%, Sharpe 4.32
  - **B: Standard** (10 slots, 8%) → ROI +26.8%, CAGR +11.8%, MaxDD 2.78%, Sharpe 3.67, **meilleur ROI/DD = 9.7x**
  - **C: Fonds** (20 slots, 4%) → ROI +20.4%, CAGR +9.1%, MaxDD 2.31%, Sharpe 3.00
  - Les ratios sont identiques quel que soit le capital (allocation en % = linéaire)

- [x] **Levier et liquidation** :
  - Ajout `leverage` dans Config, Position, Portfolio
  - `_calc_pnl` : PnL et frais sur le notionnel (marge × levier), perte cappée à la marge
  - `liquidation_price = entry * (1 - 1/leverage)` — prioritaire sur le SL
  - `apply_liquidation()` : perte = 100% de la marge restante
  - `positions_liquidated` compteur dans BacktestResult
  - 11 tests leverage/liquidation ajoutés, **80 tests passent**
  - Script `compare_leverage.py` : 1x/2x/5x/10x/20x/50x sur Profil B
  - Résultats : 2x = scaling quasi-linéaire (ROI 2.2x, DD 2.0x, 0 liquidation)
  - 5x+ : compounding rend les chiffres irréalistes, liquidations commencent

### Décision prise — Configuration Live retenue
- **Profil B: Standard Sécurisé** avec levier **2x**
  - 10 slots max, 8% allocation par trade, 20% cash reserve
  - Levier 2x, frais 0.06% taker
  - ROI attendu : ~+60% sur 26 mois | CAGR ~+25%
  - Max DD : ~5.5% | Sharpe : 3.67
  - 0 liquidation historique
  - Taille de position : $160/pos sur $1 000 (largement > minimum Binance)

### Complété — Phase 4 : Bot Live (Paper Trading Bybit Testnet)
- [x] **Étape 1 — Setup & Config** :
  - `pyproject.toml` : ajout `telethon`, `ccxt`, `python-dotenv`, `pytest-asyncio`
  - `.env.example` : template des secrets (Bybit, Telegram, capital)
  - `src/bot/config.py` : `LiveConfig` hérite de `BacktestConfig`, `from_env()` charge depuis .env
  - Défauts Profil B : 10 slots, 8% alloc, 2x levier, 0.06% fee

- [x] **Étape 2 — Modèles & Storage live** :
  - `src/bot/models.py` : `OrderSide`, `OrderType`, `OrderStatus` (enums), `LiveOrder` (dataclass)
  - `src/storage/live_schema.py` : tables `live_positions`, `live_orders`, `live_errors`
  - `src/storage/live_repository.py` : CRUD complet (save/update/delete/load positions, audit orders, log errors)
  - `src/backtest/position.py` : +3 champs optionnels (`entry_order_id`, `tp_order_ids`, `sl_order_id`), backward compatible

- [x] **Étape 3 — Exchange Client** :
  - `src/bot/exchange.py` : wrapper CCXT Bybit avec sandbox mode
  - Market/limit/stop orders, cancel, get_status, close_position_market
  - Set leverage (idempotent), retry 3x sur erreurs réseau
  - Format paires automatique (BTCUSDT → BTC/USDT:USDT)

- [x] **Étape 4 — Telegram Listener** :
  - `src/bot/listener.py` : Telethon handler sur `NewMessage`
  - Conversion message Telethon → dict compatible parsers existants
  - Dispatch async : on_signal, on_tp_update, on_sl_update
  - Réutilisation 100% du parser Phase 1 (detector + extractor)

- [x] **Étape 5 — Alerter** :
  - `src/bot/alerter.py` : alertes formatées vers canal Telegram dédié
  - Position opened/TP hit/SL hit/Abandoned/Error/Daily summary/Bot start-stop

- [x] **Étape 6 — Trading Engine** :
  - `src/bot/engine.py` : orchestrateur central
  - `on_signal` : vérifie portfolio → market buy → place 4 TPs + 1 SL → save DB → alerte
  - `on_tp_update` : vérifie fill → apply_tp → update SL → cleanup si fermé
  - `on_sl_update` : vérifie fill → cancel TPs → apply_sl → cleanup
  - Tâches périodiques : check abandoned (30j), sync balance, daily report

- [x] **Étape 7 — Recovery & Entry Point** :
  - `src/bot/recovery.py` : charge positions ouvertes depuis DB, reconstruit portfolio
  - `scripts/run_bot.py` : entry point complet avec graceful shutdown (SIGINT/SIGTERM)
  - Séquence : config → DB → exchange → Telegram → recovery → listener → periodic tasks

- [x] **Étape 8 — Tests** :
  - `tests/test_exchange.py` : 10 tests (mock CCXT, orders, balance, leverage)
  - `tests/test_listener.py` : 7 tests (dispatch signal/tp/sl/ignore)
  - `tests/test_trading_engine.py` : 7 tests (on_signal, TP hit, SL hit, abandoned, duplicates)
  - `tests/test_recovery.py` : 5 tests (recovery DB, order IDs, partial TP)
  - **113 tests passent** (80 existants + 33 nouveaux), 0 warnings

## 2026-02-17

### Complété — Migration Bybit/CCXT → Hyperliquid SDK
- [x] **Dépendances** : `ccxt>=4.0` → `hyperliquid-python-sdk` dans pyproject.toml
- [x] **Env template** : `.env.example` mis à jour (`HL_PRIVATE_KEY`, `HL_WALLET_ADDRESS`)
- [x] **Config** : `LiveConfig` → `hl_private_key`/`hl_wallet_address`, defaults Hybrid 8s/10% (alloc=10%, slots=8, fee=0.025%)
- [x] **Exchange client** : réécriture complète `src/bot/exchange.py` pour Hyperliquid SDK
  - Auth via `eth_account.Account.from_key()` + `Exchange(wallet, url, account_address=addr)`
  - `Info(url, skip_ws=True)` pour requêtes read-only
  - `_format_pair("BTCUSDT")` → `"BTC"` (HL utilise le nom nu)
  - `_round_qty()` via `szDecimals` du meta
  - Market orders via `exchange.market_open()`, TP via `exchange.order()` GTC, SL via trigger order
  - Cancel via `exchange.cancel(name, oid=int(order_id))`
  - Balance via `info.user_state(address)` → `marginSummary`
  - `get_available_pairs()` → set de coins disponibles (nouvelle méthode)
  - Paires + szDecimals cachés à l'init via `info.meta()`
  - Testnet/mainnet via `constants.TESTNET_API_URL` / `constants.MAINNET_API_URL`
- [x] **Engine filtering** : `allowed_pairs` param dans `TradingEngine.__init__`, filtrage en début de `on_signal()`
- [x] **Entry point** : `scripts/run_bot.py` mis à jour (constructeur HL + passage `allowed_pairs`)
- [x] **Tests** : `test_exchange.py` réécrit avec mocks HL SDK (14 tests), **118 tests passent**, 0 régression

### Complété — Features de robustesse
- [x] **Corrections mineures** :
  - `close_position_market()` utilise `exchange.market_close()` du SDK (plus propre)
  - Commentaire `Raw CCXT response` → `Raw Hyperliquid SDK response` dans models.py
  - Suppression appel `user_state` inutile dans `place_market_order`
- [x] **Dry-Run Mode** (`DRY_RUN=true`) :
  - `DryRunExchangeClient` hérite de `ExchangeClient`, override les méthodes mutantes
  - Se connecte au vrai exchange pour les prix, log `[DRY-RUN]` au lieu de placer des ordres
  - Fake OIDs séquentiels (≥1M), `LiveOrder` valides retournés
  - `TradingEngine` ne sait rien du dry-run (polymorphisme pur)
  - 8 tests dans `test_dry_run.py`
- [x] **Health Checks** (`src/bot/health.py`) :
  - `HealthStatus` dataclass + `check_health(exchange, telegram, db)`
  - Vérifie : exchange (+ latence), Telegram connecté, DB accessible
  - **Startup** : abort si health check fail (run_bot.py)
  - **Périodique** : chaque heure dans `run_periodic_tasks`, alerte si fail
  - 8 tests dans `test_health.py`
- [x] **Position Sync** (`src/bot/sync.py`) :
  - Compare positions exchange vs portfolio (coins actifs)
  - Détecte : `ORPHAN_DB`, `ORPHAN_EXCHANGE`, `FETCH_ERROR`
  - Détection seulement, pas d'auto-correction
  - Périodique : chaque heure + alerte Telegram
  - 6 tests dans `test_sync.py`
- [x] **Alerter** : +2 méthodes (`alert_health_status`, `alert_sync_discrepancy`)
- [x] **141 tests passent** (118 existants + 23 nouveaux), 0 régression

## 2026-02-17

### Complété — Phase live Hyperliquid Testnet

- [x] **Migration Bybit → Hyperliquid** :
  - Setup API wallet Hyperliquid (Bot_test)
  - Configuration `.env` avec HL_PRIVATE_KEY + HL_WALLET_ADDRESS
  - Resolution bug balance = $0 (API testnet quirk)

- [x] **Lancement bot en production** :
  - Mode testnet réel : `TESTNET=true`, `DRY_RUN=false`
  - Bot connecté à Hyperliquid (207 paires)
  - Telegram listener actif sur canal signaux
  - Alertes redirigées vers chat privé (8472335888)

- [x] **Correction bug alertes** :
  - Changement ALERT_CHANNEL_ID vers chat personnel (au lieu du canal signaux)

- [x] **Tests en cours** :
  - Bot en运行, en attente de signaux
  - Balance visible : $6.80 (après trade test BTC)
  - Health checks et sync position actifs

## 2026-02-19

### Complété — Corrections bugs & amélioration robustness

#### 1. Arrêt du bot
- [x] Arrêt propre du processus bot (`pkill -f "python.*run_bot"`)

#### 2. Correction bug Stop-Loss (`src/bot/exchange.py`)
- [x] **Problème** : `stop_price` pouvait être de type `Decimal` → erreur `Unknown format code 'f'` sur `%.8f`
- [x] **Fix** : Conversion explicite en `float` avant formatage à la ligne 214-229
  ```python
  stop_price_float = float(stop_price)
  logger.info(..., stop_price_float, qty)
  result = self._retry(..., coin, is_buy, qty, stop_price_float, ...)
  ```

#### 3. Amélioration Recovery (`src/bot/recovery.py`)
- [x] **Nettoyage automatique des ORPHAN_DB** : Au démarrage, vérifie chaque position DB contre l'exchange
  - Si position dans DB mais pas sur exchange → suppression automatique
  - Exemple : CCUSDT, ANIMEUSDT supprimés car fermés sur l'exchange
- [x] **Vérification des positions valides** : Affiche les positions toujours ouvertes sur l'exchange
- [x] **Fonction `cleanup_orphaned_db_positions()`** : Pour cleanup périodique si besoin

#### 4. Amélioration Sync (`src/bot/sync.py`)
- [x] **Auto-fix activé par défaut** (`auto_fix=True`)
- [x] **Suppression automatique des ORPHAN_DB** : Plus de positions fantômes dans la DB
- [x] **Logging détaillée ORPHAN_EXCHANGE** : Affiche taille des positions oubliées

#### 5. Tests
- [x] Installation dépendances manquantes (`eth-account`, `hyperliquid-python-sdk`, `telethon`, etc.)
- [x] **141 tests passent** ✅ (0 échecs, 0 warnings)

#### 6. Redémarrage bot
- [x] Bot relancé en testnet (`TESTNET=true`, `DRY_RUN=false`)
- [x] **Recovery au démarrage** : 6 positions valides recoverées
  - LAYERUSDT (50%), LINEAUSDT (75%), AAVEUSDT (75%), TRUMPUSDT (50%), POLYXUSDT (25%), MELANIAUSDT (50%)
- [x] **ORPHAN_DB nettoyées** : CCUSDT, ANIMEUSDT supprimées
- [x] **ORPHAN_EXCHANGE détectées** : 7 positions sur l'exchange non trackées (APT, BTC, USTC, ZORA, DOGE, AVNT, 2Z) — datent d'avant les corrections

### État actuel
- **Bot** : En cours d'exécution (testnet)
- **PID** : 413323
- **Capital** : $1000, levier 2x
- **Positions ouvertes** : 6 (valides, recoverées)
- **Mode** : Testnet (RESTE en testnet jusqu'à confirmation bug SL corrigé)

### À vérifier lors du prochain check
- [ ] Nouveau trade place correctement le Stop-Loss
- [ ] Plus d'erreurs `Unknown format code 'f'`
- [ ] ORPHAN_DB bien nettoyés au sync périodique
- [ ] P&L cohérent avec les trades

### Prochaine étape
- Monitorer 24-48h pour confirmer fix SL
- Puis : passer en mainnet (`TESTNET=false`) une fois confirmé
