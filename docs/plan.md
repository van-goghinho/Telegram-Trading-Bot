# Plan Directeur — Telegram Trading Bot

## Vue d'ensemble

Bot de trading crypto automatisé basé sur les signaux du canal Telegram "CryptoBigStar VIP Signal". Le projet se décompose en 3 phases séquentielles : Parser, Backtest, Bot Live.

**Stack technique :** Python 3.10+ | Pydantic v2 | SQLite | Plotly | pytest

**Dépôt :** `/home/debian/Telegram-Trading-Bot/`

---

## Structure du projet

```
Telegram-Trading-Bot/
├── src/
│   ├── models/
│   │   ├── __init__.py
│   │   └── signals.py          # Modèles Pydantic (TradingSignal, TPUpdate, SLUpdate)
│   ├── parser/
│   │   ├── __init__.py
│   │   ├── detector.py         # Détection type/version de message
│   │   ├── extractor.py        # Regex d'extraction par version (V1→V4)
│   │   └── pipeline.py         # Pipeline principal : JSON → modèles parsés
│   ├── backtest/
│   │   ├── __init__.py
│   │   ├── engine.py           # Moteur event-driven (traite signaux chronologiquement)
│   │   ├── portfolio.py        # Gestion capital, positions, allocations
│   │   └── position.py         # Track TP progressifs, calcul PnL partiel/total
│   ├── storage/
│   │   ├── __init__.py
│   │   ├── schema.py           # Création tables SQLite
│   │   └── repository.py       # CRUD signals, trades, equity, metrics
│   ├── analysis/
│   │   ├── __init__.py
│   │   ├── metrics.py          # Calcul métriques (Sharpe, drawdown, win rate…)
│   │   └── visualizer.py       # Dashboards Plotly → HTML
│   └── config.py               # Paramètres backtest (allocation, TP exit %, etc.)
├── tests/
│   ├── conftest.py             # Fixtures communes (samples V1-V4, messages types)
│   ├── test_detector.py
│   ├── test_extractor.py
│   ├── test_pipeline.py
│   ├── test_engine.py
│   ├── test_portfolio.py
│   └── test_metrics.py
├── data/
│   ├── raw/
│   │   └── result.json         # Export Telegram (131 749 messages, 86 Mo)
│   └── output/                 # Résultats backtest (SQLite, HTML)
├── docs/
│   ├── discovery.md
│   ├── research.md
│   ├── plan.md                 # Ce fichier
│   └── progress.md
├── requirements.txt
└── pyproject.toml
```

---

## Phase 1 — Parser Telegram

**Objectif :** Extraire tous les signaux et updates du JSON Telegram vers SQLite.

### Tâche 1.1 — Modèles Pydantic (`src/models/signals.py`)

Créer les modèles de données :

- `TelegramMessage` — validation brute du message JSON (id, type, date, text_entities, reply_to_message_id)
- `TradingSignal` — signal parsé unifié (toutes versions V1→V4) avec :
  - pair, entry, target_1→4, stop_loss_1/2, version
  - Métadonnées optionnelles : volume_rank, risk_level, market_cap, tradingview_url
  - Validation Pydantic : pair finit par USDT, prix en Decimal
- `TPUpdate` — update take-profit (message_id, reply_to_message_id, pair, target_number, target_price)
- `SLUpdate` — update stop-loss (même structure, stop_loss_number, stop_loss_price)

**Source de texte :** Toujours utiliser `text_entities` (pas `text`) :
```python
full_text = "".join(e["text"] for e in msg["text_entities"])
```

### Tâche 1.2 — Détecteur de type/version (`src/parser/detector.py`)

Deux niveaux de détection :

**Type de message :**
- Signal → contient "Entry:" + "Target 1:" + "Stop loss"
- TP Update → a `reply_to_message_id` + contient "✅" + "Target"
- SL Update → a `reply_to_message_id` + contient "🛑" + "Stop loss"
- Ignoré → type "service", commence par "📅" (Daily Results), "⚡⚡⚡" (Momentum)

**Version du signal (si c'est un signal) :**
- V4 → "Market Cap:" + "📊"
- V3 → "Risk Level:"
- V2 → "Volume(24H) Rank"
- V1 → fallback (date < 2024-01-15 ou format basique)

### Tâche 1.3 — Extracteur regex (`src/parser/extractor.py`)

Patterns regex modulaires par version, avec héritage V1→V2→V3→V4 :

- V1 : pair, entry, target 1-4, stop_loss (1 seul)
- V2 : + volume_rank, stop_loss_2
- V3 : + risk_level (emoji + level + reasons), is_new (🆕), volume_total_pairs
- V4 : + market_cap, tradingview_url

Patterns pour updates :
- TP : `Target N: prix ✅` (compact) ou signal complet avec ✅ (ancien format)
- SL : `Stop loss N: prix 🛑`

### Tâche 1.4 — Pipeline de traitement (`src/parser/pipeline.py`)

Workflow séquentiel :
```
result.json → charger messages
  → filtrer (ignorer service, Daily Results, Momentum)
  → détecter type (signal / TP update / SL update / inconnu)
  → extraire données (regex par version)
  → valider (Pydantic)
  → stocker (SQLite)
  → rapport (compteurs, erreurs, orphelins)
```

Contraintes :
- Charger le JSON en une passe (86 Mo = OK en RAM)
- Capturer toutes les erreurs de parsing dans une liste `errors` (jamais de crash silencieux)
- Générer un rapport final : nb signaux, nb updates, nb erreurs, taux de parsing

### Tâche 1.5 — Stockage SQLite (`src/storage/`)

Tables :
- `signals` — signaux parsés (message_id PK, pair, entry, tp1-4, sl1-2, version, timestamp…)
- `signal_updates` — updates TP/SL liés via reply_to_message_id
- Index sur : message_id, reply_to_message_id, pair, timestamp

### Tâche 1.6 — Tests Parser

- Tests unitaires par version (V1, V2, V3, V4) avec fixtures extraites du vrai JSON
- Tests updates TP (format compact + ancien format copie intégrale)
- Tests updates SL
- Tests de filtrage (Daily Results, Momentum, service ignorés)
- Test d'intégration : pipeline complet sur `result.json`
  - Seuils de validation : >30 000 signaux, >50 000 TP updates, >5 000 SL updates
  - Taux de linking TP→signal > 95%
  - Taux d'erreurs < 5%
  - Temps d'exécution < 30s

**Critère de succès Phase 1 :** Parser fonctionnel, SQLite peuplé, rapport de parsing satisfaisant.

---

## Phase 2 — Backtest Engine

**Objectif :** Simuler l'exécution des signaux et calculer la performance du canal.

**Approche :** Signal-based pur (Option A). On fait confiance aux updates du canal. Pas de données OHLCV.

### Tâche 2.1 — Configuration (`src/config.py`)

Paramètres du backtest (dataclass ou Pydantic) :
```python
initial_capital: float = 10_000       # Capital initial USDT
allocation_pct: float = 1.0           # % du capital disponible par trade
tp_exit_pcts: list[float] = [25, 25, 25, 25]  # % position fermée à chaque TP
use_sl1_only: bool = True             # Utiliser SL1 uniquement
ignore_duplicates: bool = True        # Ignorer signal si position active sur même paire
min_capital_pct: float = 1.0          # Capital minimum disponible pour trader (%)
max_open_positions: int = 0           # 0 = illimité, le capital est la vraie contrainte
skip_invalid_prices: bool = True      # Ignorer signaux avec entry >= TP1 ou entry <= SL1
abandoned_timeout_days: int = 30      # Timeout signaux sans conclusion
```

### Tâche 2.2 — Position (`src/backtest/position.py`)

Classe `Position` :
- Track l'état d'un trade (ouvert, partiellement fermé, fermé)
- Applique les sorties progressives TP (25% par palier par défaut)
- Calcule le PnL partiel à chaque TP et le PnL final (somme de toutes les sorties)
- Gère le cas SL après TP partiel (ferme le reste au prix SL)
- Gère le cas ABANDONED (timeout, ferme à 0% PnL)

### Tâche 2.3 — Portfolio (`src/backtest/portfolio.py`)

Classe `Portfolio` :
- Gère capital_disponible et capital_engagé
- Ouvre des positions (alloue capital, vérifie minimum, vérifie doublons pair)
- Ferme des positions (récupère capital + PnL)
- Enregistre l'equity curve (snapshot à chaque événement)

### Tâche 2.4 — Moteur event-driven (`src/backtest/engine.py`)

Classe `BacktestEngine` :
1. Charger signaux + updates depuis SQLite
2. Fusionner tous les événements dans une timeline chronologique unique
3. Pour chaque événement :
   - **Signal** → vérifier pas de doublon pair, capital suffisant → ouvrir position
   - **TP Update** → trouver la position via reply_to_message_id → appliquer sortie partielle
   - **SL Update** → trouver la position → fermer le reste au prix SL
4. Après le dernier événement : clôturer les positions ABANDONED (timeout)
5. Sauvegarder trades + equity curve en SQLite

Edge cases gérés :
- Signal ignoré (doublon pair active) → compteur `signals_ignored_duplicate`
- Signal ignoré (capital insuffisant) → compteur `signals_ignored_capital`
- Update orphelin (signal parent introuvable) → log warning
- TP déjà marqué hit → idempotence, ignorer
- SL puis TP sur même position → SL prioritaire, ignorer TP ultérieur

### Tâche 2.5 — Tests Backtest

- Test Position : PnL correct pour scénarios TP1 seul, TP1-4 complet, SL direct, TP1+TP2+SL
- Test Portfolio : allocation correcte, doublons ignorés, capital insuffisant géré
- Test Engine : scénario complet avec 10-20 signaux fictifs, vérifier equity curve
- Test paramétrique : comparer résultats avec allocation 0.5% vs 1% vs 2%

**Critère de succès Phase 2 :** Backtest exécuté en <10s sur 6-12 mois de données, résultats cohérents.

---

## Phase 3 — Analyse & Visualisation

**Objectif :** Calculer les métriques de performance et générer des dashboards.

### Tâche 3.1 — Métriques (`src/analysis/metrics.py`)

**Métriques de base :**
- Win Rate global (au moins TP1 atteint)
- Win Rate par TP (TP1/TP2/TP3/TP4 atteints)
- Loss Rate, Abandoned Rate
- Average Win / Average Loss
- Profit Factor (somme profits / somme pertes)
- Expectancy

**Métriques de risque :**
- Max Drawdown (% et absolu)
- Max Drawdown Duration
- Sharpe Ratio, Sortino Ratio, Calmar Ratio
- Max Win Streak / Max Loss Streak

**Métriques de capital :**
- Equity Curve
- ROI total, CAGR
- Capital Utilization (% engagé dans le temps)

**Métriques par segment :**
- Performance par paire (top 10 / bottom 10)
- Performance par risk level (Normal vs High)
- Distribution durée des trades
- Performance horaire / journalière / mensuelle

### Tâche 3.2 — Dashboards Plotly (`src/analysis/visualizer.py`)

4 dashboards HTML interactifs :

1. **Overview** — Equity curve, drawdown chart, win/loss pie, PnL distribution, monthly returns
2. **Trade Analysis** — TP progression (stacked bar), top/bottom paires, hourly heatmap, trade duration
3. **Risk Metrics** — Drawdown timeline, win/loss streaks, capital utilization, positions ouvertes simultanées
4. **Comparaison paramètres** — Overlay equity curves de plusieurs runs, sensitivity analysis

Export : `data/output/dashboard_*.html`

### Tâche 3.3 — Validation croisée Daily Results

- Parser les messages "📅 Daily Results" du canal
- Agréger nos résultats par jour
- Comparer : total signals, wins (TP1+), losses (SL)
- Seuil acceptable : écart < 5%
- Documenter les écarts systématiques

### Tâche 3.4 — Tests Analyse

- Test calcul métriques sur données synthétiques connues
- Test génération HTML (fichier créé, non vide)
- Test validation croisée sur un échantillon de Daily Results

**Critère de succès Phase 3 :** Dashboards générés, métriques cohérentes, validation croisée < 5% d'écart.

---

## Phase 4 — Bot Live (post-backtest)

**Prérequis :** Backtest montre ROI > 15% annualisé + validation OHLCV si nécessaire.

### 4.1 — Choix de l'exchange

Décision reportée après backtest. Options :
- **Bybit / OKX** (CEX) → >90% couverture paires, API mature, KYC requis
- **dYdX v4** (DEX) → ~40-50 paires, pas de KYC, couverture partielle
- **Hybride** → CEX principal + DEX fallback

Critère de décision : taux de couverture des paires du canal sur chaque plateforme.

### 4.2 — Listener Telegram (Telethon)

- Écouter les nouveaux messages du canal en temps réel
- Réutiliser le parser de la Phase 1
- Queue de traitement asynchrone

### 4.3 — Module d'exécution

- Placer ordres market/limit sur l'exchange choisi
- Placer ordres TP/SL automatiquement
- Gestion des positions (réutiliser la logique Portfolio/Position)

### 4.4 — Alertes & Monitoring

- Canal Telegram dédié pour alertes (ouverture, fermeture, erreurs)
- Logs structurés
- Dashboard live (optionnel, Phase 5)

### 4.5 — Déploiement

- VPS OVH Gravelines
- Systemd service ou Docker
- Watchdog / auto-restart

---

## Ordre d'exécution

```
Phase 1 : Parser Telegram
  1.1 Modèles Pydantic
  1.2 Détecteur type/version
  1.3 Extracteur regex
  1.4 Pipeline
  1.5 Stockage SQLite
  1.6 Tests + intégration

Phase 2 : Backtest Engine
  2.1 Configuration
  2.2 Position
  2.3 Portfolio
  2.4 Moteur event-driven
  2.5 Tests

Phase 3 : Analyse & Visualisation
  3.1 Métriques
  3.2 Dashboards Plotly
  3.3 Validation croisée
  3.4 Tests

Phase 4 : Bot Live (conditionnel)
  4.1 → 4.5
```

**Dépendances :** 1→2→3→4 (strictement séquentiel)

---

## Décisions techniques clés

| Décision | Choix | Justification |
|---|---|---|
| Source texte | `text_entities` | Toujours présent, structure normalisée (évite string vs array) |
| Détection format | Hybride (caractéristiques + date fallback) | Robuste aux variations, extensible |
| Extraction | Regex modulaires par version | Performance, contrôle précis, héritage V1→V4 |
| Validation | Pydantic v2 avec Decimal | Types stricts, pas d'erreurs d'arrondi float |
| Backtest type | Signal-based pur (Option A) | Données déjà disponibles, rapide, répond à la question "le canal est-il profitable ?" |
| Moteur backtest | Custom event-driven | Frameworks OHLCV inadaptés, ~500 lignes suffisent |
| Stockage | SQLite | Léger, SQL pour analyses ad-hoc, Pandas read_sql |
| Visualisation | Plotly → HTML | Interactif, standalone, facile à partager |
| Allocation | % capital disponible (fixe) | Simple, prévisible, configurable |
| Sorties TP | 25% par palier (défaut) | Équilibré, paramétrable pour tests de sensibilité |
| Doublons paire | Ignorer (Option A) | Simplicité, tracking du coût d'opportunité |

---

## Risques identifiés

| Risque | Impact | Mitigation |
|---|---|---|
| Parsing < 95% des signaux | Backtest biaisé | Tests d'intégration, analyse manuelle des erreurs |
| Formats imprévus (V5+) | Signaux manqués | Logging des messages non parsés, alertes |
| Signaux orphelins (sans TP/SL) | PnL incalculable | Timeout 30j → ABANDONED, clôture à 0% |
| Biais de survie (canal supprime mauvais signaux) | Surestimation performance | Phase 2b : validation OHLCV si résultats trop beaux |
| Hyperliquid inadapté (15-25% couverture) | Choix exchange limité | Alternatives CEX (Bybit/OKX) ou DEX (dYdX) identifiées |

---

## Critères de succès globaux

- [ ] Parser : >95% signaux extraits, >95% linking TP→signal, <30s exécution
- [ ] Backtest : exécuté en <10s, résultats cohérents avec Daily Results (<5% écart)
- [ ] Analyse : 4 dashboards HTML fonctionnels, métriques complètes
- [ ] Code : testé (>80% coverage), maintenable, documenté
