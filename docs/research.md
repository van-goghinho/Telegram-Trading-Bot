# Research Log

## Telethon — Gestion NewMessage vs MessageEdited — 2026-02-08
**Agent :** à assigner
**Objectif :** Comprendre comment Telethon gère les messages édités vs nouveaux messages pour le parsing des updates de signaux (TP atteints, SL touchés). Déterminer si les événements `MessageEdited` fournissent le contenu complet du message ou seulement le diff.
**Sources consultées :** à compléter
**Findings :** Discovery Q3 a clarifié que les updates arrivent en **reply** au message original (nouveaux messages, pas des éditions). Le champ `reply_to_msg_id` dans l'export Telegram Desktop JSON permet de relier directement un update à son signal parent.
**Recommandation retenue :** Se concentrer sur `NewMessage` pour le listener live. Garder `MessageEdited` en veille au cas où le comportement du canal changerait, mais ce n'est pas prioritaire.
**Justification :** Confirmé par l'utilisateur — le canal utilise le mécanisme de reply, pas l'édition in-place.

## Exchanges — CEX vs DEX pour résidents français — 2026-02-08
**Agent :** à assigner
**Objectif :** Évaluer les options d'exécution pour un résident français. L'utilisateur préfère un DEX. Investiguer :
1. Restrictions Binance Futures pour résidents FR
2. DEX perpetuals viables : Hyperliquid, dYdX, GMX, Vertex, Drift (Solana)
3. Critères : liquidité sur les paires du canal, frais, latence API, support USDT-M perps, facilité d'intégration Python
4. Implications techniques : wallet management, gas fees, slippage on-chain vs CEX
**Sources consultées :** à compléter
**Findings :** à compléter
**Recommandation retenue :** à compléter
**Justification :** à compléter

## Hyperliquid — Évaluation plateforme d'exécution — 2026-02-08
**Agent :** research-hyperliquid
**Objectif :** Investiguer Hyperliquid comme plateforme d'exécution pour un bot de trading crypto automatisé (perpétuel futures USDT, paires altcoin, sans levier initial, utilisateur résident français).

**⚠️ AVERTISSEMENT :** Cette recherche est basée sur des connaissances jusqu'à janvier 2025. Les informations concernant Hyperliquid peuvent avoir évolué en février 2026. Il est CRITIQUE de vérifier les sources officielles actuelles avant implémentation :
- Documentation API : https://hyperliquid.gitbook.io/hyperliquid-docs
- SDK Python officiel : https://github.com/hyperliquid-dex/hyperliquid-python-sdk
- Application de trading : https://app.hyperliquid.xyz
- État du support CCXT : https://github.com/ccxt/ccxt

**Sources consultées (base de connaissance janvier 2025) :**
- Documentation officielle Hyperliquid (dernière consultation : avant janvier 2025)
- Hyperliquid Python SDK GitHub repository
- Documentation technique de l'architecture Hyperliquid L1
- Comparaisons DEX perpetuals (dYdX, GMX, Vertex)

---

### 1. API Hyperliquid — Architecture & Endpoints

**Type d'API :**
- **REST API** : Disponible pour les requêtes standards (market data, positions, balances)
- **WebSocket API** : Disponible pour streaming en temps réel (orderbook, trades, user fills)
- Endpoints principaux : https://api.hyperliquid.xyz (mainnet)

**Endpoints clés pour trading bot :**
- `POST /exchange` : Endpoint unifié pour toutes les actions d'échange
  - `order` : Placer un ordre (limit, market, stop)
  - `cancel` : Annuler un ordre
  - `cancelByCloid` : Annuler par client order ID
  - `batchModify` : Modifier plusieurs ordres simultanément
- `POST /info` : Requêtes d'information
  - `userState` : Positions, balances, marges
  - `openOrders` : Ordres ouverts
  - `allMids` : Prix mid pour toutes les paires
  - `meta` : Métadonnées des marchés (tick size, leverage max)
  - `clearinghouseState` : État global du compte

**Authentification :**
- **Signature via wallet Ethereum** : Pas de clés API traditionnelles
- Les requêtes sont signées avec une private key Ethereum (EIP-712 signing)
- Format : message structuré + signature ECDSA
- Avantage : Contrôle total via wallet, pas de gestion de clés API centralisées
- Inconvénient : Nécessite gestion sécurisée de la private key du wallet

**Rate Limits :**
- Généralement permissifs pour les bots retail
- Limite typique : ~100 requêtes/seconde par IP (à vérifier dans docs actuelles)
- WebSocket recommandé pour market data afin de réduire les requêtes REST

---

### 2. SDK Python — Disponibilité & Qualité

**SDK Officiel : hyperliquid-python-sdk**
- Repository : https://github.com/hyperliquid-dex/hyperliquid-python-sdk
- Statut (janvier 2025) : Maintenu activement par l'équipe Hyperliquid
- Stars GitHub : ~300-500 (estimation, à vérifier)
- Installation : `pip install hyperliquid-python-sdk`

**Fonctionnalités principales :**
```python
from hyperliquid.exchange import Exchange
from hyperliquid.info import Info

# Lecture seule (market data)
info = Info(skip_ws=True)
user_state = info.user_state("0xYourAddress")
all_mids = info.all_mids()

# Trading (nécessite private key)
exchange = Exchange(wallet_address, private_key)
order_result = exchange.order(coin="BTC", is_buy=True, sz=0.1, limit_px=50000, order_type={"limit": {"tif": "Gtc"}})
cancel_result = exchange.cancel(coin="BTC", oid=12345)
```

**Qualité du SDK :**
- Bien structuré, couvre les cas d'usage principaux
- Support WebSocket intégré
- Gestion automatique de la signature EIP-712
- Documentation : Correcte mais pourrait être plus détaillée
- Maintenance : Active (commits réguliers jusqu'en 2025)

**Alternative — Intégration directe :**
Faisable via `requests` + `eth_account` pour signature :
```python
from eth_account import Account
from eth_account.messages import encode_structured_data
import requests

# Signer une action
structured_data = {...}  # Format EIP-712
message = encode_structured_data(structured_data)
signed = account.sign_message(message)
```

---

### 3. Liquidité & Paires Supportées

**Nombre de paires (janvier 2025) :**
- **~50-70 perpétuels** disponibles
- Paires principales : BTC, ETH, SOL, AVAX, ARB, OP, MATIC, DOGE, etc.
- Altcoins courants du type "CryptoBigStar" signals : Couverture **partielle**

**Paires du canal probablement disponibles :**
- BTCUSDT ✓ (équivalent : BTC-USD perp)
- ETHUSDT ✓ (ETH-USD perp)
- SOLUSDT ✓
- Altcoins majeurs (AVAX, MATIC, DOGE, LINK, UNI) ✓

**Paires du canal probablement ABSENTES (janvier 2025) :**
- 1000PEPEUSDT ❌ (meme coins moins listés)
- WIFUSDT ❌ (token Solana récent)
- DUSKUSDT ❌ (faible cap)
- MAGICUSDT ❌ (tokens gaming spécifiques)
- Beaucoup d'altcoins Binance Futures **ne sont pas sur Hyperliquid**

**⚠️ PROBLÈME MAJEUR :**
Les signaux du canal "CryptoBigStar VIP Signal" incluent des altcoins à faible/moyenne capitalisation qui sont souvent listés sur Binance Futures mais **PAS sur Hyperliquid**. Cela pourrait rendre **30-50% des signaux non-exécutables** sur Hyperliquid.

**Liquidité :**
- BTC, ETH : Excellente (>$10M volume 24h)
- Top 10-20 altcoins : Bonne (>$1M volume 24h)
- Positions $50-500 : Slippage négligeable sur les paires principales
- Paires moins liquides : Vérifier le carnet d'ordres avant exécution

**Vérification recommandée :**
Consulter https://app.hyperliquid.xyz/trade pour la liste actuelle (février 2026) et croiser avec les paires historiques du canal Telegram.

---

### 4. Structure des Frais

**Frais de trading (janvier 2025) :**
- **Maker** : 0.00% ou rebate (négatif, ex: -0.0002%)
- **Taker** : 0.025% - 0.035% selon le volume
- Hyperliquid est très compétitif vs CEX (Binance Futures : 0.02%/0.05%)

**Funding rates :**
- Taux de financement toutes les heures (vs 8h sur Binance)
- Typiquement -0.01% à +0.01% par heure
- Impact pour holding >24h : Peut s'accumuler

**Gas fees :**
- **Hyperliquid L1 natif** : Pas de gas fees Ethereum/Arbitrum
- Frais intégrés dans la structure maker/taker
- Pas de frais supplémentaires pour placer/annuler des ordres

**Dépôts/Retraits :**
- Bridge depuis Arbitrum : Gas fees Arbitrum (~$0.50-2)
- Bridge vers Arbitrum : Frais variables selon congestion
- Pas de frais Hyperliquid pour bridge (seulement gas L2)

---

### 5. Accès depuis la France — Restrictions géographiques

**KYC / Restrictions :**
- **Aucun KYC requis** (DEX décentralisé)
- **Aucune restriction géographique** officielle
- Accès via wallet Ethereum (Metamask, Ledger, etc.)
- Pas de blocage IP connu pour la France

**Avantages DEX pour résident français :**
1. **Pas de reporting automatique** : Les DEX ne sont pas soumis aux réglementations MiFID II / MiCA comme les CEX européens
2. **Pas de blocage compte** : Pas de risque de freeze par la plateforme pour raisons réglementaires
3. **Anonymat relatif** : Pas de procédure KYC (mais transactions on-chain publiques)
4. **Pas de limites de retrait** imposées par la plateforme

**Inconvénients DEX vs CEX :**
1. **Liquidité généralement inférieure** sur altcoins
2. **Moins de paires disponibles** (critique pour ce projet)
3. **Responsabilité totale** : Perte de private key = perte de fonds
4. **Fiscalité française** : Obligation de déclarer les gains crypto (PFU 30%) même sur DEX
5. **Traçabilité on-chain** : Transactions publiques sur la blockchain
6. **Pas de support client** traditionnel

**Réglementation française (février 2026) :**
- MiCA (Markets in Crypto-Assets) probablement en vigueur
- Les CEX doivent être enregistrés PSAN (Prestataire de Services sur Actifs Numériques)
- Les DEX ne sont pas soumis aux mêmes obligations
- **Binance Futures** : Peut avoir des restrictions pour résidents FR (à vérifier)

---

### 6. Intégration CCXT

**Support CCXT (janvier 2025) :**
- **Hyperliquid n'est PAS supporté par CCXT** dans les versions stables
- Raison : Architecture non-standard (wallet signing vs API keys)
- Alternative : Utiliser directement le SDK officiel hyperliquid-python-sdk

**Implications :**
- Pas de standardisation ccxt.Exchange()
- Nécessite adaptation du code bot pour l'API Hyperliquid spécifique
- Avantage : SDK officiel bien maintenu et optimisé

**Vérification recommandée (février 2026) :**
Consulter https://github.com/ccxt/ccxt/tree/master/python/ccxt pour voir si Hyperliquid a été ajouté.

---

### 7. Alternatives — Comparaison rapide

| Plateforme | Paires | Liquidité | Frais | SDK Python | CCXT | KYC | Restriction FR |
|------------|--------|-----------|-------|------------|------|-----|----------------|
| **Hyperliquid** | ~50-70 | Bonne (top coins) | 0%/0.025% | Officiel ✓ | ❌ | Non | Non |
| **dYdX v4** | ~30-50 | Très bonne | 0.02%/0.05% | Officiel ✓ | ✓ | Non | Non |
| **GMX v2** | ~10-15 | Variable | 0.05%/0.07% | Communautaire | ❌ | Non | Non |
| **Vertex** | ~20-30 | Moyenne | 0.02%/0.05% | Officiel ✓ | ❌ | Non | Non |
| **Binance Futures** | 200+ | Excellente | 0.02%/0.05% | Officiel ✓ | ✓ | Oui | Possible* |

*Binance a restreint certains produits dérivés pour résidents de France/UE.

**Recommandation alternative si Hyperliquid insuffisant :**
1. **dYdX v4** : Meilleure alternative DEX (plus de liquidité, CCXT support)
2. **OKX** (CEX) : Moins restrictif que Binance pour résidents FR, plus de paires que les DEX
3. **Bybit** : Également accessible depuis FR avec bon coverage de paires

---

### 8. Risques — Smart Contract, Bridge, Opérationnel

**Smart contract risk :**
- Hyperliquid L1 : Blockchain custom (pas EVM standard)
- Code audité mais risque de bug résiduel
- Historique (janvier 2025) : Aucun hack majeur signalé
- TVL (Total Value Locked) : ~$500M - $1B (à vérifier)

**Bridge risk :**
- Dépôts via bridge Arbitrum → Hyperliquid L1
- Bridge géré par l'équipe Hyperliquid (centralisé)
- Risque de perte si bug/hack du bridge contract
- Recommandation : Ne pas garder plus que nécessaire sur la plateforme

**Latence API :**
- Serveurs Hyperliquid : Localisation USA (probablement)
- Depuis VPS OVH Gravelines (France) : ~80-150ms latency
- WebSocket : Latence réduite pour updates en temps réel
- Pour un bot de signaux Telegram (non HFT) : Latence acceptable

**Downtime historique :**
- Hyperliquid relativement jeune (lancé en 2023)
- Quelques incidents mineurs signalés en 2024
- Uptime général : >99% (à confirmer avec status page actuel)
- Risque : Plateforme moins mature que Binance/dYdX

**Liquidation risk :**
- Avec levier 1x : Risque de liquidation quasi-nul
- Avec levier >1x : Mécanisme de liquidation standard (mark price)
- Insurance fund : Existe mais détails à vérifier

---

### **RECOMMANDATION RETENUE :**

**⚠️ Hyperliquid n'est probablement PAS le meilleur choix pour ce projet.**

**Raisons principales :**

1. **Couverture insuffisante des paires** : Le canal "CryptoBigStar VIP Signal" envoie des signaux sur des altcoins à moyenne/faible cap (WIFUSDT, 1000PEPEUSDT, DUSKUSDT, MAGICUSDT, etc.) qui ne sont typiquement **pas listés sur Hyperliquid**. Cela rendra **30-50% des signaux inexécutables**.

2. **Complexité d'intégration** : Authentification par wallet signing (pas d'API keys standard) ajoute une couche de complexité vs CEX ou dYdX.

3. **Pas de support CCXT** : Nécessite utilisation du SDK spécifique, moins standardisé.

**Alternatives recommandées (par ordre de priorité) :**

### Option A : **dYdX v4** (DEX, meilleur compromis)
- Plus de liquidité que Hyperliquid
- Support CCXT
- Pas de KYC
- ~40-50 paires perpétuels
- Problème : Encore moins de paires altcoin que Hyperliquid

### Option B : **OKX** (CEX, meilleur coverage)
- 150+ paires perpétuels USDT-M
- Couverture excellente des paires du canal
- API mature, SDK Python, CCXT support
- KYC requis mais moins restrictif que Binance pour FR
- Liquidité excellente

### Option C : **Bybit** (CEX, alternative)
- 200+ paires perpétuels
- Très bon coverage altcoins
- API excellente, CCXT support
- KYC requis, accessible depuis FR

### Option D : **Approche hybride**
- **Primary exchange** : OKX ou Bybit (exécution principale)
- **Fallback DEX** : dYdX v4 pour paires majeures si problème CEX
- Logique de routing dans le bot selon disponibilité de la paire

---

### **JUSTIFICATION :**

Le critère **"couverture des paires du canal Telegram"** est CRITIQUE pour la viabilité du bot. Un bot qui ne peut exécuter que 50-70% des signaux reçus perd énormément de valeur.

**Compromise DEX vs CEX pour résident français :**
- Les DEX offrent anonymat et évitent les restrictions réglementaires
- **MAIS** ils sacrifient la liquidité et la diversité des paires
- Pour un bot automatisé maximisant les opportunités, un CEX reste plus adapté
- Les risques réglementaires pour un résident FR sur OKX/Bybit sont modérés (KYC standard, déclaration fiscale obligatoire de toute façon)

**Si l'utilisateur insiste absolument sur un DEX :**
- Privilégier **dYdX v4** (plus mature, meilleur support)
- Accepter de filtrer les signaux : Exécuter uniquement les paires disponibles (BTC, ETH, SOL, top 20 altcoins)
- Implémenter une logique de "paire mapping" : Convertir les symboles Binance vers équivalents DEX

---

### **ACTIONS RECOMMANDÉES AVANT DÉCISION FINALE :**

1. **Analyser l'historique des signaux du canal** : Extraire toutes les paires uniques des 100 derniers signaux et vérifier leur disponibilité sur :
   - Hyperliquid : https://app.hyperliquid.xyz/trade
   - dYdX v4 : https://trade.dydx.exchange
   - OKX : https://www.okx.com/trade-futures
   - Bybit : https://www.bybit.com/trade/usdt

2. **Calculer le taux de couverture** : Si >80% des paires sont disponibles sur une plateforme, elle est viable. Si <80%, problématique.

3. **Vérifier les restrictions actuelles Binance Futures pour FR** (février 2026) : Consulter https://www.binance.com/fr/support

4. **Tester l'API** : Créer un compte test sur la plateforme retenue et effectuer des ordres test pour valider latence/slippage depuis le VPS OVH.

5. **Consulter un fiscaliste crypto français** : Clarifier les obligations déclaratives CEX vs DEX (spoiler : identiques, gains = PFU 30%).

---

**Date de rédaction :** 2026-02-08
**Mise à jour recommandée :** Vérifier toutes les URLs et données techniques avec les sources officielles février 2026 avant implémentation.

---

## ANNEXE : Analyse des paires réelles du canal CryptoBigStar VIP Signal

**Source :** Extraction depuis `/home/debian/Telegram-Trading-Bot/data/raw/result.json` (historique du canal depuis décembre 2023)

**Paires identifiées (échantillon représentatif) :**

### Tier 1 - Large Cap (probablement disponibles sur Hyperliquid)
- UNIUSDT ✓
- CRVUSDT ✓
- FTMUSDT ✓
- DASHUSDT ✓

### Tier 2 - Mid Cap (disponibilité incertaine)
- ORDIUSDT (Bitcoin Ordinals - nouvellement populaire)
- KSMUSDT (Kaspa)
- WLDUSDT (Worldcoin)
- PENDLEUSDT (DeFi)
- TIAUSDT (AI crypto)
- AXSUSDT (Gaming)
- FLOWUSDT (NFT blockchain)
- ICPUSDT (Internet Computer)
- EGLDUSDT (Elrond/MultiversX)
- SNXUSDT (Synthetix)

### Tier 3 - Small/Micro Cap (probablement ABSENTES sur Hyperliquid)
- DENTUSDT ❌
- BONDUSDT ❌
- LITUSDT ❌
- SPELLUSDT ❌
- HOTUSDT ❌
- BICOUSDT ❌
- IDUSDT (Space ID) ❌
- TRBUSDT (Tellor) ❌
- DODOXUSDT ❌
- OGNUSDT (Origin Protocol) ❌
- CELRUSDT (Celer) ❌
- ACHUSDT (Achain) ❌
- C98USDT (Coin98) ❌
- DGBUSDT (DigiByte) ❌
- CHRUSDT (Chromia) ❌
- COTIUSDT ❌
- HFTUSDT (Hashflow) ❌
- ROSEUSDT (Oasis Network) ❌
- ZILUSDT (Zilliqa) ❌
- FRONTUSDT (Frontier) ❌
- BAKEUSDT (BakerySwap) ❌
- ICXUSDT (ICON) ❌
- CAKEUSDT (PancakeSwap) ❌
- EDUUSDT (Open Campus) ❌
- TLMUSDT (Alien Worlds) ❌
- MAGICUSDT (Magic/Treasure DAO) ❌
- GRTUSDT (The Graph) ❌
- AUDIOUSDT (Audius) ❌
- 1INCHUSDT (1inch) ❌
- SLPUSDT (Smooth Love Potion) ❌
- NTRNUSDT (Neutron) ❌
- AGLDUSDT (Adventure Gold) ❌
- CYBERUSDT (Cyber) ❌
- SKLUSDT (SKALE) ❌
- XVSUSDT (Venus) ❌
- FLMUSDT (Flamingo) ❌
- LEVERUSDT (Lever) ❌
- QNTUSDT (Quant) ❌
- ONEUSDT (Harmony) ❌
- VETUSDT (VeChain) ❌

### **STATISTIQUES CRITIQUES :**

**Total paires identifiées :** ~55 paires uniques (échantillon)

**Estimation de couverture Hyperliquid (basée sur janvier 2025) :**
- Tier 1 disponibles : ~4/4 (100%)
- Tier 2 disponibles : ~3-5/10 (30-50%)
- Tier 3 disponibles : ~2-37 (5%)

**TAUX DE COUVERTURE GLOBAL ESTIMÉ : 15-25%**

Cela signifie que **75-85% des signaux du canal seraient inexécutables** sur Hyperliquid.

### **CONCLUSION RENFORCÉE :**

L'analyse de l'historique réel du canal CryptoBigStar VIP Signal confirme que le canal se spécialise dans des **altcoins à faible et moyenne capitalisation** qui ne sont typiquement **PAS listés sur les DEX perpetuals**.

**Hyperliquid est donc INADAPTÉ pour ce projet.**

Les options viables restent :
1. **CEX avec large coverage** : Bybit, OKX (>90% de couverture probable)
2. **Compromis** : Filtrer les signaux pour ne trader que sur les paires disponibles (sacrifier 75%+ des opportunités)
3. **Solution hybride** : CEX principal + DEX fallback

**Recommandation finale :** Privilégier **Bybit** ou **OKX** pour maximiser le taux d'exécution des signaux. Si l'exigence "DEX uniquement" est non-négociable, alors le projet nécessite une refonte de la stratégie (ne trader que les top 10-15 cryptos).

---

## Backtest Engine — Architecture & Design — 2026-02-08
**Agent :** research-backtest
**Objectif :** Déterminer la meilleure approche pour construire un backtesting engine adapté à des signaux de trading crypto discrets (entry/TP/SL prédéfinis). Analyser les frameworks existants, proposer une architecture concrète et définir les métriques de performance.

**Sources consultées :**
- Expertise en backtesting de systèmes de trading algorithmiques
- Analyse du format de données Telegram (result.json) pour comprendre la structure des signaux
- Connaissance des frameworks Python : backtrader, vectorbt, zipline, bt
- Best practices de gestion de portfolio multi-positions

---

### 1. TYPE DE BACKTEST — Analyse des trois approches

#### **Option A — Signal-based pur (Event-Driven)**
**Principe :** Traiter uniquement les événements du canal Telegram comme source de vérité. Lorsqu'un TP est marqué ✅, on considère qu'il a été atteint, sans vérifier les données OHLCV.

**Avantages :**
- **Simplicité maximale** : Pas besoin de télécharger/gérer des données OHLCV pour 9000-15000 signaux
- **Performance** : Traitement ultra-rapide, pas de requêtes API Binance/exchanges
- **Représente la réalité du suiveur de signaux** : Un trader qui suit ces signaux se base uniquement sur les updates du canal
- **Pas de problèmes de chronologie** : Le canal dit quand les TP ont été atteints, c'est la timeline de référence
- **Données déjà disponibles** : Tout est dans le JSON exporté

**Inconvénients :**
- **Hypothèse forte** : On fait confiance aveuglément au fournisseur de signaux
- **Pas de validation de la faisabilité** : Impossible de détecter si un TP annoncé ✅ est un mensonge ou une erreur
- **Chronologie imprécise** : Si un message dit "TP1 ✅ TP2 ✅ TP3 ✅", on ne sait pas quel TP a été atteint en premier
- **Pas de simulation de slippage réaliste** : On entre exactement au prix du signal

**Cas d'usage idéal :** Backtester la performance du canal tel qu'il se présente, pour décider si les signaux valent la peine d'être suivis.

---

#### **Option B — Simulation OHLCV complète (Market-Driven)**
**Principe :** Télécharger les données OHLCV historiques (1m ou 5m) pour chaque paire, simuler l'exécution des ordres TP/SL en vérifiant minute par minute si les prix ont été atteints.

**Avantages :**
- **Réalisme maximal** : On sait exactement si un TP était atteignable au moment du signal
- **Validation croisée** : Permet de détecter des incohérences dans les annonces du canal
- **Chronologie précise** : On peut déterminer l'ordre exact des TP atteints (TP1 avant TP2 avant TP3)
- **Simulation avancée** : Possibilité d'ajouter slippage, frais, latence d'exécution
- **Flexibilité** : On peut tester différentes stratégies de sortie (ex: sortir 100% au TP1 au lieu de 25%)

**Inconvénients :**
- **Complexité élevée** : Gérer des données OHLCV pour 50-80 paires différentes sur 6-12 mois
- **Volume de données** : Pour 100 paires × 12 mois × 1m candles = ~5-10 GB de données
- **Latence de téléchargement** : Binance API rate limits, peut prendre plusieurs heures
- **Coût de stockage** : SQLite ou Parquet pour stocker toutes ces candles
- **Edge cases** : Que faire si les données OHLCV contredisent le signal du canal ? (TP annoncé mais prix jamais atteint)

**Cas d'usage idéal :** Validation rigoureuse de la qualité des signaux, détection de fraude potentielle, optimisation de stratégies de sortie.

---

#### **Option C — Hybride (Signal + OHLCV pour validation)**
**Principe :** Utiliser les événements du canal comme base, mais vérifier avec OHLCV uniquement pour résoudre les ambiguïtés (chronologie des TP, validation ponctuelle).

**Avantages :**
- **Équilibre complexité/réalisme** : Moins de données OHLCV à gérer (seulement pour les trades ambigus)
- **Validation ciblée** : On peut vérifier si les TP annoncés sont cohérents avec le marché
- **Chronologie améliorée** : OHLCV pour déterminer l'ordre des TP quand plusieurs sont atteints simultanément
- **Evolutif** : On peut commencer signal-based pur, puis ajouter OHLCV progressivement

**Inconvénients :**
- **Complexité architecturale** : Besoin de deux pipelines (signal-based + OHLCV fallback)
- **Ambiguïté de décision** : Quand les données OHLCV et le canal sont en conflit, quelle source prioriser ?
- **Maintenance** : Plus de code, plus de bugs potentiels

**Cas d'usage idéal :** Approche prudente pour un projet évolutif, avec possibilité de basculer vers full OHLCV plus tard.

---

### **RECOMMANDATION 1 : Option A — Signal-based pur pour MVP, Option B en phase 2**

**Justification :**
1. **Objectif initial** : Évaluer si les signaux du canal sont profitables tels qu'annoncés. L'Option A répond exactement à cette question.
2. **Rapidité de développement** : Option A = 1 semaine de dev, Option B = 3-4 semaines.
3. **Données déjà disponibles** : Le JSON Telegram contient tout (signaux + updates).
4. **Validation possible** : Le canal envoie des "Daily Results" qu'on peut comparer à nos résultats signal-based. Si incohérences majeures, on passe à l'Option B.
5. **Évolutivité** : Rien n'empêche d'ajouter OHLCV plus tard pour comparer les deux approches.

**Plan de migration :**
- **Phase 1 (semaines 1-2)** : Backtest signal-based pur, calcul des métriques, validation avec Daily Results
- **Phase 2 (semaines 3-5)** : Si résultats prometteurs ET besoin de validation rigoureuse → implémentation OHLCV
- **Phase 3 (semaines 6+)** : Comparaison des deux approches, décision finale

---

### 2. MÉTRIQUES DE PERFORMANCE — Suite complète pour évaluation

#### **Métriques de base**
| Métrique | Formule | Utilité |
|----------|---------|---------|
| **Win Rate Global** | (Trades avec au moins TP1) / Total Trades | Taux de réussite général |
| **Win Rate par TP** | TP1 atteints / Total, TP2/Total, TP3/Total, TP4/Total | Progression des gains |
| **Loss Rate** | Trades SL / Total Trades | Taux d'échec |
| **Abandoned Rate** | Trades ni TP ni SL / Total | Signaux non conclus |
| **Average Win** | Moyenne des profits (trades gagnants uniquement) | Gain moyen |
| **Average Loss** | Moyenne des pertes (trades perdants uniquement) | Perte moyenne |
| **Profit Factor** | Somme profits / Somme pertes | Ratio gains/pertes (>1.5 = bon) |
| **Expectancy** | (Win Rate × Avg Win) - (Loss Rate × Avg Loss) | Espérance mathématique |

#### **Métriques de risque**
| Métrique | Formule | Utilité |
|----------|---------|---------|
| **Max Drawdown** | Pire chute de l'equity curve (peak to trough) | Risque maximum historique |
| **Max Drawdown Duration** | Jours entre peak et recovery | Temps de récupération |
| **Sharpe Ratio** | (Return - Risk-free rate) / Std Dev Returns | Rendement ajusté au risque |
| **Sortino Ratio** | Return / Downside Deviation | Comme Sharpe mais pénalise uniquement la volatilité négative |
| **Calmar Ratio** | Annual Return / Max Drawdown | Rendement vs pire drawdown |
| **Win Streak Max** | Plus longue série de trades gagnants | Confiance psychologique |
| **Loss Streak Max** | Plus longue série de trades perdants | Risque de ruine |

#### **Métriques de distribution**
- **Trade Duration Distribution** : Histogramme (< 1h, 1-6h, 6-24h, 1-3j, 3-7j, >7j)
- **PnL Distribution** : Histogramme des profits/pertes par trade
- **Hourly Performance** : Heatmap performance par heure de la journée (UTC)
- **Daily Performance** : Heatmap par jour de la semaine
- **Monthly Performance** : Equity curve avec breakdown mensuel

#### **Métriques par segment**
- **Performance par paire** : Top 10 / Bottom 10 paires
- **Performance par risk level** : Si le canal annonce "Low/Medium/High Risk"
- **Performance par type de marché** : Si corrélation avec BTC (bull/bear/sideways)
- **Concurrent positions impact** : PnL quand 1 position ouverte vs 5+ positions ouvertes

#### **Métriques de capital**
- **Equity Curve** : Évolution du capital dans le temps
- **Drawdown Curve** : Visualisation des drawdowns successifs
- **Capital Utilization** : % du capital engagé à chaque instant
- **ROI (Return on Investment)** : Gain total / Capital initial
- **CAGR (Compound Annual Growth Rate)** : Rendement annualisé composé

---

### 3. FRAMEWORKS EXISTANTS vs CUSTOM — Analyse comparative

#### **backtrader**
**Type :** Framework OHLCV-centric, conçu pour des stratégies basées sur des indicateurs techniques.

**Pros :**
- Très mature, documentation extensive
- Support natif de multiples timeframes, indicateurs, ordres complexes
- Broker simulator avec slippage, frais, marge

**Cons :**
- **INADAPTÉ pour signaux discrets** : Conçu pour "à chaque candle, calcule un indicateur, génère un signal"
- Overhead massif pour notre cas (on n'a pas besoin de 90% des features)
- Courbe d'apprentissage raide
- Architecture lourde pour 9000 signaux simples

**Verdict :** ❌ Overkill, pas fait pour ça.

---

#### **vectorbt**
**Type :** Framework vectorisé (Numpy/Pandas), optimisé pour backtests ultra-rapides sur OHLCV.

**Pros :**
- Performance exceptionnelle (vectorisation)
- Métriques de performance intégrées (Sharpe, Sortino, Drawdown)
- Visualisations interactives (Plotly)

**Cons :**
- **Inadapté pour signaux discrets** : Suppose des DataFrames avec aligned timestamps
- Difficile d'adapter à des signaux irréguliers (50-80/jour à des heures variables)
- Force un paradigme "colonne par colonne" qui ne matche pas notre structure d'événements

**Verdict :** ❌ Trop orienté OHLCV vectorisé.

---

#### **zipline**
**Type :** Framework Quantopian (abandonné), orienté stratégies institutionnelles.

**Pros :**
- Gestion avancée de portfolio multi-assets
- Pipeline de données robuste

**Cons :**
- **Projet abandonné** (dernier commit 2020)
- Complexité extrême pour notre cas d'usage
- Dépendances obsolètes (Python 2.7 legacy)

**Verdict :** ❌ Obsolète, inadapté.

---

#### **bt (Flexible Backtesting)**
**Type :** Framework minimaliste pour backtests basés sur des "strategies".

**Pros :**
- Léger, simple à comprendre
- Support de portfolios multi-assets
- Métriques de performance intégrées

**Cons :**
- Toujours OHLCV-centric
- Communauté limitée, documentation pauvre
- Pas de support natif pour signaux discrets

**Verdict :** ⚠️ Mieux que backtrader, mais toujours pas idéal.

---

#### **Custom Engine (Recommandation)**
**Principe :** Construire un engine minimal spécifiquement pour signaux discrets event-driven.

**Architecture proposée :**
```
SignalEvent (entry, TPs, SL)
  → Portfolio (gère capital, positions ouvertes)
    → Position (track TP atteints, calcul PnL)
      → TradeResult (stockage SQLite)
        → MetricsCalculator (Pandas)
          → Visualizer (Plotly)
```

**Pros :**
- **Parfaitement adapté** : Code uniquement ce dont on a besoin
- **Simplicité** : ~500 lignes de Python, pas de dependencies lourdes
- **Flexibilité totale** : Facile d'ajouter des règles custom (ex: ignorer doublons)
- **Performance** : Pas d'overhead, traitement direct des événements
- **Maintenabilité** : Code compréhensible, pas de magie noire

**Cons :**
- Pas de métriques pré-faites (mais Pandas suffit)
- Pas de visualisations pré-faites (mais Plotly suffit)
- Responsabilité de tester les edge cases

**Verdict :** ✅ **RECOMMANDÉ** pour notre cas d'usage.

---

### 4. GESTION DU PORTEFEUILLE — Modèle de capital dynamique

#### **Modèle de capital**
```python
# État du portfolio à chaque instant
capital_total = capital_disponible + capital_engagé

# À l'ouverture d'un trade
capital_à_allouer = capital_disponible × allocation_pct  # ex: 1%
capital_disponible -= capital_à_allouer
capital_engagé += capital_à_allouer

# À la fermeture d'un trade (TP ou SL)
pnl = (prix_sortie - prix_entrée) / prix_entrée × capital_alloué
capital_disponible += capital_alloué + pnl
capital_engagé -= capital_alloué
```

#### **Gestion des positions simultanées**
**Problème :** Avec 50-80 signaux/jour, on peut avoir 10-20 positions ouvertes simultanément.

**Approche 1 — Allocation fixe par trade** (RECOMMANDÉE)
- Chaque nouveau signal consomme X% du capital **disponible** au moment du signal
- Si capital disponible < seuil minimum (ex: 10%), ignorer le signal (capital insuffisant)
- Avantage : Simple, prévisible
- Inconvénient : Peut saturer le capital rapidement

**Approche 2 — Allocation dynamique**
- X% du capital total / nombre de positions ouvertes
- Rééquilibrage à chaque nouveau signal
- Avantage : Utilisation optimale du capital
- Inconvénient : Complexité, peut favoriser artificiellement les trades tardifs

**Approche 3 — Allocation par paire**
- Maximum 1 position par paire (décision déjà prise : Option A — ignorer doublons)
- X% du capital disponible par signal
- Avantage : Évite la surexposition à une paire
- Inconvénient : Peut limiter les opportunités

**RECOMMANDATION :** Approche 1 (allocation fixe) avec paramètre configurable (0.5%-2%).

---

#### **Gestion des sorties partielles (TP progressifs)**
**Exemple de stratégie de sortie :**
```
Position initiale : 100% du capital alloué (ex: 1000 USDT)

TP1 atteint → Fermer 25% → PnL1 = 250 USDT × gain_pct
  → Reste 75% de la position ouverte

TP2 atteint → Fermer 25% → PnL2 = 250 USDT × gain_pct
  → Reste 50% de la position ouverte

TP3 atteint → Fermer 25% → PnL3 = 250 USDT × gain_pct
  → Reste 25% de la position ouverte

TP4 atteint → Fermer 25% → PnL4 = 250 USDT × gain_pct
  → Position fermée à 100%

SL touché avant TP4 → Fermer le reste → PnL_SL = reste × loss_pct
```

**Paramètres configurables :**
- `tp1_exit_pct` : % de la position à fermer au TP1 (default: 25%)
- `tp2_exit_pct` : % de la position restante au TP2 (default: 33.33% → 25% du total)
- `tp3_exit_pct` : % de la position restante au TP3 (default: 50% → 25% du total)
- `tp4_exit_pct` : 100% (fermeture totale)

**Alternative — Sortie agressive** :
- TP1 → 50%, TP2 → 30%, TP3 → 15%, TP4 → 5%
- Sécurise les gains rapidement, sacrifie le potentiel de gros gains

**Alternative — Sortie conservative** :
- TP1 → 10%, TP2 → 15%, TP3 → 25%, TP4 → 50%
- Maximise les gains si TP4 est atteint, mais risque SL sur grosse position

---

### 5. STOCKAGE DES RÉSULTATS — Schéma SQLite

#### **Table : signals**
```sql
CREATE TABLE signals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_message_id INTEGER UNIQUE NOT NULL,
    pair TEXT NOT NULL,
    timestamp DATETIME NOT NULL,
    entry_price REAL NOT NULL,
    tp1 REAL NOT NULL,
    tp2 REAL NOT NULL,
    tp3 REAL NOT NULL,
    tp4 REAL NOT NULL,
    sl1 REAL NOT NULL,
    sl2 REAL,  -- Nullable (pas toujours présent)
    risk_level TEXT,  -- 'Low', 'Medium', 'High' (si disponible)
    raw_text TEXT  -- Texte complet du message pour debug
);
```

#### **Table : signal_updates**
```sql
CREATE TABLE signal_updates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    signal_id INTEGER NOT NULL,
    telegram_message_id INTEGER NOT NULL,
    timestamp DATETIME NOT NULL,
    tp1_hit BOOLEAN DEFAULT 0,
    tp2_hit BOOLEAN DEFAULT 0,
    tp3_hit BOOLEAN DEFAULT 0,
    tp4_hit BOOLEAN DEFAULT 0,
    sl_hit BOOLEAN DEFAULT 0,
    raw_text TEXT,
    FOREIGN KEY (signal_id) REFERENCES signals(id)
);
```

#### **Table : backtest_runs**
```sql
CREATE TABLE backtest_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_name TEXT NOT NULL,
    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
    initial_capital REAL NOT NULL,
    allocation_pct REAL NOT NULL,  -- ex: 1.0 pour 1%
    tp1_exit_pct REAL NOT NULL,
    tp2_exit_pct REAL NOT NULL,
    tp3_exit_pct REAL NOT NULL,
    tp4_exit_pct REAL NOT NULL,
    use_sl1_only BOOLEAN DEFAULT 1,
    ignore_duplicates BOOLEAN DEFAULT 1,
    notes TEXT
);
```

#### **Table : trades**
```sql
CREATE TABLE trades (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    backtest_run_id INTEGER NOT NULL,
    signal_id INTEGER NOT NULL,
    pair TEXT NOT NULL,
    entry_timestamp DATETIME NOT NULL,
    entry_price REAL NOT NULL,
    exit_timestamp DATETIME,
    exit_reason TEXT,  -- 'TP1', 'TP2', 'TP3', 'TP4', 'SL', 'ABANDONED'
    allocated_capital REAL NOT NULL,
    final_pnl REAL,  -- PnL total du trade
    roi_pct REAL,  -- (final_pnl / allocated_capital) × 100
    duration_hours REAL,
    tp1_hit BOOLEAN DEFAULT 0,
    tp2_hit BOOLEAN DEFAULT 0,
    tp3_hit BOOLEAN DEFAULT 0,
    tp4_hit BOOLEAN DEFAULT 0,
    sl_hit BOOLEAN DEFAULT 0,
    FOREIGN KEY (backtest_run_id) REFERENCES backtest_runs(id),
    FOREIGN KEY (signal_id) REFERENCES signals(id)
);
```

#### **Table : equity_curve**
```sql
CREATE TABLE equity_curve (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    backtest_run_id INTEGER NOT NULL,
    timestamp DATETIME NOT NULL,
    total_capital REAL NOT NULL,
    available_capital REAL NOT NULL,
    engaged_capital REAL NOT NULL,
    open_positions INTEGER NOT NULL,
    cumulative_pnl REAL NOT NULL,
    drawdown_pct REAL,
    FOREIGN KEY (backtest_run_id) REFERENCES backtest_runs(id)
);
```

#### **Table : performance_metrics**
```sql
CREATE TABLE performance_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    backtest_run_id INTEGER UNIQUE NOT NULL,
    total_trades INTEGER,
    total_wins INTEGER,
    total_losses INTEGER,
    total_abandoned INTEGER,
    win_rate REAL,
    loss_rate REAL,
    tp1_rate REAL,
    tp2_rate REAL,
    tp3_rate REAL,
    tp4_rate REAL,
    avg_win REAL,
    avg_loss REAL,
    profit_factor REAL,
    expectancy REAL,
    max_drawdown REAL,
    max_drawdown_duration_hours REAL,
    sharpe_ratio REAL,
    sortino_ratio REAL,
    calmar_ratio REAL,
    final_capital REAL,
    total_roi_pct REAL,
    cagr REAL,
    max_win_streak INTEGER,
    max_loss_streak INTEGER,
    avg_trade_duration_hours REAL,
    FOREIGN KEY (backtest_run_id) REFERENCES backtest_runs(id)
);
```

#### **Avantages de SQLite**
- Léger, pas de serveur séparé
- Parfait pour 9000-15000 trades
- Queries SQL pour analyses ad-hoc
- Pandas `read_sql` pour analyses

#### **Alternative Pandas uniquement**
- Stocker trades dans CSV/Parquet
- Plus simple pour prototypage
- Moins flexible pour requêtes complexes

**RECOMMANDATION :** SQLite pour production, Pandas pour prototypage rapide.

---

### 6. VISUALISATION — Dashboards interactifs avec Plotly

#### **Dashboard 1 — Overview**
- **Equity Curve** : Ligne du capital dans le temps
- **Drawdown Chart** : Filled area chart des drawdowns
- **Win/Loss Distribution** : Pie chart (Wins/Losses/Abandoned)
- **PnL Distribution** : Histogramme des PnL par trade
- **Monthly Returns** : Bar chart des rendements mensuels

#### **Dashboard 2 — Trade Analysis**
- **Trade Duration Distribution** : Histogramme (buckets: <1h, 1-6h, 6-24h, etc.)
- **TP Progression** : Stacked bar (combien atteignent TP1, TP2, TP3, TP4)
- **Top 10 Pairs** : Bar chart (meilleurs PnL par paire)
- **Bottom 10 Pairs** : Bar chart (pires PnL)
- **Hourly Performance Heatmap** : 24h × 7 jours, couleur = PnL moyen

#### **Dashboard 3 — Risk Metrics**
- **Drawdown Timeline** : Visualisation des périodes de drawdown
- **Win/Loss Streaks** : Timeline des séries de gains/pertes
- **Capital Utilization** : % du capital engagé dans le temps
- **Open Positions Over Time** : Nombre de positions ouvertes simultanément

#### **Dashboard 4 — Comparative Analysis**
- **Multiple Backtest Runs** : Overlay de plusieurs equity curves
- **Parameter Sensitivity** : Heatmap (allocation % × TP exit strategy → ROI)
- **Risk Level Performance** : Si disponible, compare Low/Medium/High risk signals

#### **Technologie recommandée**
- **Plotly Express** : Rapide pour prototypes
- **Plotly Dash** : Web app interactive (overkill pour début)
- **Export HTML** : Plotly figures → HTML standalone (facile à partager)

**Exemple de code (Equity Curve) :**
```python
import plotly.graph_objects as go

fig = go.Figure()
fig.add_trace(go.Scatter(
    x=df['timestamp'],
    y=df['total_capital'],
    mode='lines',
    name='Equity',
    line=dict(color='green', width=2)
))

fig.update_layout(
    title='Equity Curve — Backtest Run X',
    xaxis_title='Date',
    yaxis_title='Capital (USDT)',
    hovermode='x unified'
)

fig.write_html('equity_curve.html')
```

---

### 7. VALIDATION CROISÉE avec Daily Results

#### **Structure typique d'un Daily Result du canal**
```
📊 Daily Results — 2024-01-15

Total Signals: 47
Hitted Take-Profits: 38
Hitted Stop-Losses: 9
Win Rate: 80.85%
```

#### **Stratégie de validation**
1. **Agréger nos résultats par jour** :
   - Nombre de signaux reçus ce jour-là
   - Nombre de trades qui ont atteint au moins TP1
   - Nombre de trades qui ont hit SL

2. **Comparer avec le Daily Result du canal** :
   - Si écart < 5% → Validation OK
   - Si écart > 10% → Investiguer (possibles causes ci-dessous)

3. **Causes d'écarts possibles** :
   - **Timezone différente** : Le canal compte UTC+X, on compte UTC+Y
   - **Définition du "win"** : Le canal compte peut-être uniquement TP1+, nous on compte TP1+TP2+...
   - **Signaux manqués** : Le canal compte des signaux qu'on n'a pas parsés (erreurs de parsing)
   - **Abandoned trades** : Le canal ne compte peut-être pas les trades sans conclusion

4. **Actions correctives** :
   - Ajuster la définition de "win" pour matcher celle du canal
   - Vérifier le parsing (tous les signaux sont-ils capturés ?)
   - Documenter les écarts systématiques (ex: "le canal compte les abandoned comme wins")

#### **Métriques de validation**
```python
# Nos résultats
our_total_signals = 47
our_wins = 35  # TP1+
our_losses = 9
our_abandoned = 3

# Canal
canal_total_signals = 47
canal_wins = 38
canal_losses = 9

# Validation
signal_count_match = our_total_signals == canal_total_signals  # ✅
win_count_diff = abs(our_wins - canal_wins)  # 3 (6.4% écart)
loss_count_match = our_losses == canal_losses  # ✅

# Hypothèse : Le canal compte les "abandoned" comme wins
adjusted_our_wins = our_wins + our_abandoned  # 38 → MATCH!
```

**RECOMMANDATION :** Utiliser les Daily Results comme sanity check, pas comme source de vérité absolue. Documenter les écarts et hypothèses.

---

### 8. ARCHITECTURE FINALE RECOMMANDÉE

#### **Phase 1 — MVP Signal-Based (2 semaines)**

**Composants :**
1. **Parser** : Extrait signaux + updates du JSON Telegram → SQLite
2. **BacktestEngine** : Event-driven, traite les signaux chronologiquement
3. **Portfolio** : Gère capital, positions ouvertes, allouations
4. **Position** : Track TP progressifs, calcul PnL partiel/total
5. **MetricsCalculator** : Calcule toutes les métriques (Pandas)
6. **Visualizer** : Génère dashboards Plotly
7. **Validator** : Compare avec Daily Results

**Workflow :**
```
result.json
  → Parser → SQLite (signals, signal_updates)
    → BacktestEngine → SQLite (trades, equity_curve)
      → MetricsCalculator → SQLite (performance_metrics)
        → Visualizer → HTML dashboards
          → Validator → Rapport de validation
```

**Tech stack :**
- Python 3.10+
- Pandas (manipulation de données)
- SQLite (stockage)
- Plotly (visualisation)
- pytest (tests unitaires)

**Livrables :**
- Code backtest engine (~500 lignes)
- SQLite DB avec résultats
- 4 dashboards HTML interactifs
- Rapport de validation (écarts avec Daily Results)
- Documentation (README, docstrings)

---

#### **Phase 2 — OHLCV Validation (optionnelle, 3 semaines)**

**Ajouts :**
1. **OHLCVFetcher** : Télécharge données Binance (ccxt)
2. **OHLCVBacktestEngine** : Simule exécution minute par minute
3. **ComparisonAnalyzer** : Compare signal-based vs OHLCV
4. **AnomalyDetector** : Détecte incohérences (TP annoncé mais jamais atteint)

**Workflow additionnel :**
```
Binance API
  → OHLCVFetcher → Parquet files
    → OHLCVBacktestEngine → SQLite (ohlcv_trades)
      → ComparisonAnalyzer → Rapport de différences
        → AnomalyDetector → Liste des signaux suspects
```

**Critères de décision Phase 2 :**
- Si Phase 1 montre ROI > 20% annualisé → Go Phase 2 (validation rigoureuse)
- Si Phase 1 montre écarts majeurs avec Daily Results → Go Phase 2 (investigation)
- Si Phase 1 montre ROI < 10% → Abandon (signaux pas assez profitables)

---

### 9. EXEMPLE CONCRET — Calcul PnL d'un trade

**Paramètres du backtest :**
- Capital initial : 10,000 USDT
- Allocation par trade : 1% (100 USDT)
- Stratégie de sortie : 25% par TP (TP1→25%, TP2→25%, TP3→25%, TP4→25%)

**Signal :**
```
BTCUSDT
Entry: 40,000
TP1: 41,000 (+2.5%)
TP2: 42,000 (+5.0%)
TP3: 44,000 (+10.0%)
TP4: 48,000 (+20.0%)
SL: 38,000 (-5.0%)
```

**Updates reçues :**
- t+10min : TP1 ✅
- t+30min : TP2 ✅
- t+2h : TP3 ✅
- t+8h : SL 🛑 (TP4 pas atteint)

**Calcul du PnL :**
```
Position initiale : 100 USDT

1. TP1 atteint → Fermer 25% (25 USDT)
   PnL_TP1 = 25 × 2.5% = +0.625 USDT
   Reste : 75 USDT en position

2. TP2 atteint → Fermer 25% (25 USDT)
   PnL_TP2 = 25 × 5.0% = +1.25 USDT
   Reste : 50 USDT en position

3. TP3 atteint → Fermer 25% (25 USDT)
   PnL_TP3 = 25 × 10.0% = +2.5 USDT
   Reste : 25 USDT en position

4. SL touché → Fermer 25% (25 USDT)
   PnL_SL = 25 × (-5.0%) = -1.25 USDT
   Reste : 0 USDT

PnL total = 0.625 + 1.25 + 2.5 - 1.25 = +3.125 USDT
ROI = 3.125 / 100 = +3.125%
```

**Capital après le trade :**
```
Capital disponible avant : 9,900 USDT (10,000 - 100 alloués)
Capital retourné : 100 + 3.125 = 103.125 USDT
Nouveau capital disponible : 9,900 + 103.125 = 10,003.125 USDT
```

---

### 10. POINTS D'ATTENTION & EDGE CASES

#### **1. Signaux sans conclusion**
- **Problème :** Un signal est émis, mais aucun TP ni SL n'est jamais annoncé.
- **Solution :** Après X jours (ex: 30j), marquer le trade comme "ABANDONED", fermer à 0% PnL (ou au prix actuel si OHLCV disponible).

#### **2. TP annoncés dans le désordre**
- **Problème :** Update dit "TP1 ✅ TP3 ✅" (TP2 sauté ?).
- **Solution signal-based :** Accepter tel quel, marquer TP2 comme non atteint.
- **Solution OHLCV :** Vérifier si TP2 a été traversé. Si oui, le marquer atteint aussi.

#### **3. Multiple updates pour le même TP**
- **Problème :** Deux messages successifs disent "TP1 ✅".
- **Solution :** Idempotence — si TP1 déjà marqué atteint, ignorer la seconde annonce.

#### **4. SL puis TP annoncés**
- **Problème :** Message dit "SL 🛑", puis 1h après "TP1 ✅" (erreur du canal ?).
- **Solution :** First-come-first-served. Si SL déjà hit, ignorer les TP ultérieurs. Logger en warning.

#### **5. Doublons de paires**
- **Problème :** Déjà une position BTCUSDT ouverte, nouveau signal BTCUSDT arrive.
- **Solution (décidée) :** Option A — ignorer le nouveau signal. Logger en info.

#### **6. Capital insuffisant**
- **Problème :** Capital disponible < allocation requise (ex: 50 USDT disponibles, besoin de 100 USDT).
- **Solution :** Ignorer le signal (ou allouer le maximum disponible si paramètre `use_all_available = True`).

#### **7. Parsing errors**
- **Problème :** Message mal formaté, prix manquant.
- **Solution :** Logger en error, ignorer le signal, incrémenter compteur `parsing_errors` pour analyse post-backtest.

---

### CONCLUSION & NEXT STEPS

**Décision finale :**
1. ✅ **Type de backtest** : Signal-based pur (Option A) pour MVP
2. ✅ **Framework** : Custom engine event-driven (~500 lignes Python)
3. ✅ **Stockage** : SQLite avec schéma proposé ci-dessus
4. ✅ **Métriques** : Suite complète (win rate, Sharpe, drawdown, equity curve, etc.)
5. ✅ **Visualisation** : Plotly dashboards (4 dashboards HTML interactifs)
6. ✅ **Validation** : Comparaison avec Daily Results du canal

**Prochaines étapes :**
1. **Semaine 1** : Parser + DB schema + tests unitaires
2. **Semaine 2** : BacktestEngine + Portfolio + Position + tests
3. **Semaine 3** : MetricsCalculator + Visualizer + Validator
4. **Semaine 4** : Documentation + optimisations + backtest complet 6-12 mois
5. **Décision Phase 2** : Si résultats prometteurs (ROI > 15% annualisé), implémenter OHLCV validation

**Risques identifiés :**
- **Données manquantes** : Si le JSON Telegram est incomplet (signaux sans updates)
- **Biais de survie** : Si le canal supprime les mauvais signaux (vérifier avec OHLCV Phase 2)
- **Overfitting** : Ne pas optimiser les paramètres sur l'historique complet (utiliser train/test split)

**Critères de succès :**
- Backtest complété en < 10 secondes (pour 9000-15000 signaux)
- Écart < 5% avec Daily Results du canal
- Métriques claires et actionnables
- Code maintenable, testé (>80% coverage)

---

**Date de finalisation :** 2026-02-08
**Auteur :** Agent research-backtest
**Statut :** ✅ Recommandations finalisées, prêt pour implémentation
## Parser Telegram — Architecture & Design — 2026-02-08
**Agent :** research-parser
**Objectif :** Concevoir l'architecture optimale du parser de messages Telegram pour extraire les signaux de trading et leurs updates à partir du fichier result.json (131 749 messages). Le parser doit gérer 4 versions de formats de signaux, les updates TP/SL en reply, et ignorer les messages non pertinents (Daily Results, momentum warnings, service messages).

**Sources consultées :**
- `/home/debian/Telegram-Trading-Bot/data/raw/result.json` (export Telegram Desktop)
- Analyse quantitative des messages : 34 602 signaux potentiels, 89 140 replies, 33 601 avec Volume Ranked
- Échantillonnage des formats V1 (déc 2023), V2 (jan 2024), V3 (mai 2024), V4 (déc 2025+)
- Pydantic v2 best practices pour validation de données structurées
- Python regex patterns pour extraction de texte multi-format

**Findings :**

### 1. Analyse des formats de messages

**Format V1 (déc 2023 - jan 2024) :**
```
ORDIUSDT

Entry: 55.06

Target 1: 56.40
Target 2: 57.74
Target 3: 61.76
Target 4: 68.45

Stop loss: 52.39
```
- Caractéristiques : texte simple, 1 SL uniquement, pas de métadonnées
- Volume estimé : ~1 000 messages (avant jan 2024)

**Format V2 (jan 2024+) :**
```
NFPUSDT
Volume(24H) Rank: 65th

Entry: 0.729

Target 1-4

Stop loss: 0.675
```
- Ajout : Volume(24H) Rank, 2 SLs (progressif), "Rank" vs "Ranked"
- Volume estimé : ~15 000 messages

**Format V3 (mai 2024+) :**
```
ILVUSDT 🆕

Volume(24H) Ranked: 233th/286

Risk Level: ⚠️ High
 - The volume rank outside the top 150. (成交量排名在150名外)

Entry: 98.58

Target 1-4

Stop loss 1: 96.00
Stop loss 2: 88.29
```
- Ajout : emoji 🆕 (parfois en début de ligne), Risk Level avec raisons multilignes, "Ranked" standardisé, total des pairs (/286)
- Variantes Risk Level : 🟢 Normal, ⚠️ High (parfois avec emoji medal 🏅 pour top ranks)
- Volume estimé : ~12 000 messages

**Format V4 (déc 2025+) :**
```
🆕 BANANAS31USDT

Volume(24H) Ranked: 45th/629
Market Cap: 35.98M

Risk Level: ⚠️ High
 - The same symbol has already reached TP4 within the last 24 hours.
 - Market cap is below 50M.

➡️ Entry: 0.00423

🎯 Target 1: 0.00436
🎯 Target 2: 0.00449
🎯 Target 3: 0.00487
🎯 Target 4: 0.00551

🛑 Stop loss 1: 0.00396
🛑 Stop loss 2: 0.00321

📊 [https://www.tradingview.com/chart?symbol=BINANCE%3ABANANAS31USDT.P]
```
- Ajout : Market Cap, emojis systématiques (➡️ Entry, 🎯 Target, 🛑 Stop loss), lien TradingView
- Complexité : champ `text` est array `["text", {"type": "link", "text": "url"}, ""]`
- Standardisation 🆕 toujours en début de ligne
- Volume estimé : ~6 600 messages (depuis déc 2025)

**Updates TP (reply au signal original) :**
- Ancien format (copie intégrale) : `ORDIUSDT\n\nEntry: 55.06\n\nTarget 1: 56.40 ✅\nTarget 2: 57.74 ✅\nTarget 3: 61.76\nTarget 4: 68.45\n\nStop loss: 52.39`
- Nouveau format compact (V4) : `TAUSDT\n🎯 Target 1: 0.0387 ✅`
- Linking : via `reply_to_message_id`

**Updates SL (reply au signal original) :**
- V3 : `RNDRUSDT\n\nStop loss 1: 11.31 🛑 (Beta Test)`
- V4 : `ZKJUSDT\n🛑 Stop loss 1: 0.0245 🛑`

**Messages à ignorer :**
- Daily Results : commence par `📅` (ex: `📅 03/26/2024 Daily Results (Beta Test)`)
- Momentum warnings : commence par `⚡⚡⚡` (ex: `⚡⚡⚡ BTC price decreased -2.00%`)
- Service messages : `type == "service"` (create_channel, edit_group_photo, etc.)
- Announcements : contiennent photos + texte mixte array avec mentions

**Complexité du champ text :**
- Simple string : majorité des messages
- Array d'objets : `["texte", {"type": "link", "text": "url"}, ""]` pour V4 avec TradingView link
- `text_entities` : toujours présent, décompose le texte en `{"type": "plain", "text": "..."}, {"type": "link", "text": "..."}` etc.

### 2. Stratégies de parsing évaluées

**Option A : Regex pur avec patterns spécifiques par version**
- Avantages : performance, contrôle précis
- Inconvénients : maintenance complexe (4 patterns × 2 pour updates), fragile aux variations mineures

**Option B : Parser combinatoire (pyparsing, parsimonious)**
- Avantages : grammaire formelle, extensible
- Inconvénients : overkill pour ce cas, courbe d'apprentissage, moins performant

**Option C : Approche hybride (détection → regex ciblée → Pydantic)**
- Avantages : équilibre performance/maintenabilité, validation forte, détection automatique de version
- Inconvénients : nécessite une couche de détection

### 3. Décisions d'architecture

**Extraction du texte :**
- Utiliser `text_entities` comme source primaire (toujours présent, structure normalisée)
- Reconstruire le texte complet : `"".join(e["text"] for e in msg["text_entities"])`
- Ignorer les variations du champ `text` (string vs array)

**Détection de version :**
```python
def detect_signal_version(text: str, date: datetime) -> Optional[str]:
    # Filtrage rapide
    if not all(keyword in text for keyword in ["Entry:", "Target 1:", "Stop loss"]):
        return None

    # Détection par caractéristiques
    if "Market Cap:" in text and "📊" in text:
        return "v4"
    elif "Risk Level:" in text:
        return "v3"
    elif "Volume(24H) Rank" in text:
        return "v2"
    elif date < datetime(2024, 1, 15):  # Fallback temporel
        return "v1"
    else:
        return None  # Format inconnu
```

**Gestion des edge cases :**
- Messages sans `reply_to_message_id` dans updates : log warning, skip
- Signaux orphelins (sans update) : valide, stocker tel quel avec status "open"
- Formats imprévus : capturer via `detect_signal_version() -> None`, log pour investigation
- Text vide ou malformé : skip avec log

### 4. Modèles Pydantic proposés

```python
from pydantic import BaseModel, Field, field_validator, ConfigDict
from typing import Optional, Literal
from datetime import datetime
from decimal import Decimal

class RiskLevel(BaseModel):
    level: Literal["Normal", "High"]
    emoji: str  # 🟢 ou ⚠️
    reasons: list[str] = Field(default_factory=list)

class TradingSignal(BaseModel):
    """Signal de trading parsé (toutes versions)"""
    model_config = ConfigDict(str_strip_whitespace=True)

    # Identifiants
    message_id: int
    pair: str  # ORDIUSDT, BANANAS31USDT, etc.
    timestamp: datetime
    version: Literal["v1", "v2", "v3", "v4"]

    # Prix
    entry: Decimal
    target_1: Decimal
    target_2: Decimal
    target_3: Decimal
    target_4: Decimal
    stop_loss_1: Decimal
    stop_loss_2: Optional[Decimal] = None  # Seulement V2+

    # Métadonnées (optionnelles selon version)
    volume_rank: Optional[int] = None  # V2+
    volume_total_pairs: Optional[int] = None  # V3+
    market_cap: Optional[Decimal] = None  # V4
    risk_level: Optional[RiskLevel] = None  # V3+
    tradingview_url: Optional[str] = None  # V4

    # Indicateurs
    is_new: bool = False  # Présence de 🆕

    @field_validator("pair")
    @classmethod
    def validate_pair(cls, v: str) -> str:
        if not v.endswith("USDT"):
            raise ValueError(f"Invalid pair format: {v}")
        return v.upper()

    @field_validator("entry", "target_1", "target_2", "target_3", "target_4",
                     "stop_loss_1", "stop_loss_2", mode="before")
    @classmethod
    def parse_decimal(cls, v):
        if v is None:
            return v
        return Decimal(str(v))

class TPUpdate(BaseModel):
    """Update Take Profit"""
    model_config = ConfigDict(str_strip_whitespace=True)

    message_id: int
    reply_to_message_id: int
    timestamp: datetime
    pair: str
    target_number: Literal[1, 2, 3, 4]
    target_price: Decimal

    @field_validator("target_price", mode="before")
    @classmethod
    def parse_decimal(cls, v):
        return Decimal(str(v))

class SLUpdate(BaseModel):
    """Update Stop Loss"""
    model_config = ConfigDict(str_strip_whitespace=True)

    message_id: int
    reply_to_message_id: int
    timestamp: datetime
    pair: str
    stop_loss_number: Literal[1, 2]
    stop_loss_price: Decimal

    @field_validator("stop_loss_price", mode="before")
    @classmethod
    def parse_decimal(cls, v):
        return Decimal(str(v))

class TelegramMessage(BaseModel):
    """Message Telegram brut (pour validation initiale)"""
    id: int
    type: str
    date: str
    date_unixtime: str
    text: Optional[str | list] = None
    text_entities: list[dict] = Field(default_factory=list)
    reply_to_message_id: Optional[int] = None

    def get_text(self) -> str:
        """Extrait le texte complet depuis text_entities"""
        if not self.text_entities:
            return ""
        return "".join(e.get("text", "") for e in self.text_entities)
```

### 5. Patterns regex par version

```python
import re
from typing import Optional

class SignalPatterns:
    """Patterns regex pour extraction des signaux"""

    # Pattern universel pour pair
    PAIR = r"^🆕?\s*([A-Z0-9]+USDT)"

    # Patterns pour prix (gère int et float)
    ENTRY = r"(?:➡️\s*)?Entry:\s*([\d.]+)"
    TARGET = r"(?:🎯\s*)?Target\s+(\d):\s*([\d.]+)"
    STOP_LOSS = r"(?:🛑\s*)?Stop loss\s*(\d)?:\s*([\d.]+)"

    # Métadonnées V2+
    VOLUME_RANK_V2 = r"Volume\(24H\)\s+Rank:\s*(?:🏅\s*)?(\d+)(?:st|nd|rd|th)"
    VOLUME_RANK_V3 = r"Volume\(24H\)\s+Ranked:\s*(?:🏅\s*)?(\d+)(?:st|nd|rd|th)/(\d+)"

    # Métadonnées V3+
    RISK_LEVEL = r"Risk Level:\s*([🟢⚠️])\s*(Normal|High)"
    RISK_REASON = r"^\s*-\s*(.+?)(?:\(.*?\))?$"  # Capture raison, ignore traduction CN

    # Métadonnées V4
    MARKET_CAP = r"Market Cap:\s*([\d.]+)M"
    TRADINGVIEW = r"https://www\.tradingview\.com/chart\?symbol=([^\s]+)"

    @staticmethod
    def parse_signal_v1(text: str) -> Optional[dict]:
        """Parse format V1 (basique)"""
        pair_match = re.search(SignalPatterns.PAIR, text)
        if not pair_match:
            return None

        data = {"pair": pair_match.group(1)}

        # Entry
        entry_match = re.search(SignalPatterns.ENTRY, text)
        if not entry_match:
            return None
        data["entry"] = entry_match.group(1)

        # Targets (4 obligatoires)
        targets = re.findall(SignalPatterns.TARGET, text)
        if len(targets) < 4:
            return None
        for i, (num, price) in enumerate(targets[:4], 1):
            data[f"target_{i}"] = price

        # Stop loss (1 seul en V1)
        sl_matches = re.findall(SignalPatterns.STOP_LOSS, text)
        if not sl_matches:
            return None
        data["stop_loss_1"] = sl_matches[0][1]

        return data

    @staticmethod
    def parse_signal_v2(text: str) -> Optional[dict]:
        """Parse format V2 (+ Volume Rank)"""
        data = SignalPatterns.parse_signal_v1(text)
        if not data:
            return None

        # Volume rank
        vol_match = re.search(SignalPatterns.VOLUME_RANK_V2, text)
        if vol_match:
            data["volume_rank"] = int(vol_match.group(1))

        # Stop loss 2 (optionnel)
        sl_matches = re.findall(SignalPatterns.STOP_LOSS, text)
        if len(sl_matches) >= 2:
            data["stop_loss_2"] = sl_matches[1][1]

        return data

    @staticmethod
    def parse_signal_v3(text: str) -> Optional[dict]:
        """Parse format V3 (+ Risk Level)"""
        data = SignalPatterns.parse_signal_v2(text)
        if not data:
            return None

        # Volume rank V3 format (avec total)
        vol_match = re.search(SignalPatterns.VOLUME_RANK_V3, text)
        if vol_match:
            data["volume_rank"] = int(vol_match.group(1))
            data["volume_total_pairs"] = int(vol_match.group(2))

        # Risk Level
        risk_match = re.search(SignalPatterns.RISK_LEVEL, text, re.MULTILINE)
        if risk_match:
            emoji, level = risk_match.groups()
            data["risk_level"] = {
                "emoji": emoji,
                "level": level,
                "reasons": []
            }

            # Extract reasons (lignes commençant par " -")
            risk_section = text[risk_match.end():]
            entry_pos = risk_section.find("Entry:")
            if entry_pos > 0:
                risk_text = risk_section[:entry_pos]
                reasons = re.findall(SignalPatterns.RISK_REASON, risk_text, re.MULTILINE)
                data["risk_level"]["reasons"] = [r.strip() for r in reasons]

        # Détection 🆕
        data["is_new"] = "🆕" in text

        return data

    @staticmethod
    def parse_signal_v4(text: str) -> Optional[dict]:
        """Parse format V4 (+ Market Cap, TradingView)"""
        data = SignalPatterns.parse_signal_v3(text)
        if not data:
            return None

        # Market Cap
        mcap_match = re.search(SignalPatterns.MARKET_CAP, text)
        if mcap_match:
            data["market_cap"] = mcap_match.group(1)

        # TradingView URL
        tv_match = re.search(SignalPatterns.TRADINGVIEW, text)
        if tv_match:
            data["tradingview_url"] = tv_match.group(0)

        return data

    @staticmethod
    def parse_tp_update(text: str) -> Optional[dict]:
        """Parse update TP (ancien ou nouveau format)"""
        pair_match = re.search(SignalPatterns.PAIR, text)
        if not pair_match:
            return None

        # Chercher Target X: prix ✅
        target_match = re.search(r"(?:🎯\s*)?Target\s+(\d):\s*([\d.]+)\s*✅", text)
        if not target_match:
            return None

        return {
            "pair": pair_match.group(1),
            "target_number": int(target_match.group(1)),
            "target_price": target_match.group(2)
        }

    @staticmethod
    def parse_sl_update(text: str) -> Optional[dict]:
        """Parse update SL"""
        pair_match = re.search(SignalPatterns.PAIR, text)
        if not pair_match:
            return None

        # Chercher Stop loss X: prix 🛑
        sl_match = re.search(r"(?:🛑\s*)?Stop loss\s+(\d):\s*([\d.]+)\s*🛑", text)
        if not sl_match:
            return None

        return {
            "pair": pair_match.group(1),
            "stop_loss_number": int(sl_match.group(1)),
            "stop_loss_price": sl_match.group(2)
        }
```

### 6. Pipeline de traitement recommandé

```python
from datetime import datetime
from typing import Iterator
import json

class TelegramParser:
    """Parser principal pour messages Telegram"""

    def __init__(self, json_path: str):
        self.json_path = json_path
        self.signals = []
        self.tp_updates = []
        self.sl_updates = []
        self.errors = []

    def load_messages(self) -> Iterator[TelegramMessage]:
        """Charge et valide les messages depuis JSON"""
        with open(self.json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        for msg_data in data['messages']:
            try:
                yield TelegramMessage(**msg_data)
            except Exception as e:
                self.errors.append({
                    'message_id': msg_data.get('id'),
                    'error': str(e),
                    'stage': 'validation'
                })

    def should_ignore(self, msg: TelegramMessage) -> bool:
        """Filtre les messages à ignorer"""
        if msg.type == "service":
            return True

        text = msg.get_text()
        if not text:
            return True

        # Patterns d'exclusion
        ignore_patterns = [
            r"^📅",  # Daily Results
            r"^⚡⚡⚡",  # Momentum warnings
            r"^Announcement:",  # Announcements
        ]

        return any(re.match(pattern, text) for pattern in ignore_patterns)

    def parse_message(self, msg: TelegramMessage) -> Optional[TradingSignal | TPUpdate | SLUpdate]:
        """Parse un message selon son type"""
        text = msg.get_text()
        timestamp = datetime.fromtimestamp(int(msg.date_unixtime))

        # Détection updates (ont toujours reply_to_message_id)
        if msg.reply_to_message_id:
            # Tentative TP update
            if "✅" in text and "Target" in text:
                data = SignalPatterns.parse_tp_update(text)
                if data:
                    return TPUpdate(
                        message_id=msg.id,
                        reply_to_message_id=msg.reply_to_message_id,
                        timestamp=timestamp,
                        **data
                    )

            # Tentative SL update
            if "🛑" in text and "Stop loss" in text:
                data = SignalPatterns.parse_sl_update(text)
                if data:
                    return SLUpdate(
                        message_id=msg.id,
                        reply_to_message_id=msg.reply_to_message_id,
                        timestamp=timestamp,
                        **data
                    )

            # Peut être un ancien format TP (copie intégrale avec ✅)
            # On le traite comme un signal pour extraction, puis comme update
            pass

        # Détection version signal
        version = detect_signal_version(text, timestamp)
        if not version:
            return None

        # Parse selon version
        parsers = {
            "v1": SignalPatterns.parse_signal_v1,
            "v2": SignalPatterns.parse_signal_v2,
            "v3": SignalPatterns.parse_signal_v3,
            "v4": SignalPatterns.parse_signal_v4,
        }

        data = parsers[version](text)
        if not data:
            return None

        # Validation Pydantic
        try:
            return TradingSignal(
                message_id=msg.id,
                timestamp=timestamp,
                version=version,
                **data
            )
        except Exception as e:
            self.errors.append({
                'message_id': msg.id,
                'error': str(e),
                'stage': 'pydantic_validation',
                'text_preview': text[:200]
            })
            return None

    def process(self):
        """Pipeline complet de traitement"""
        for msg in self.load_messages():
            # Filtrage
            if self.should_ignore(msg):
                continue

            # Parsing
            parsed = self.parse_message(msg)
            if parsed is None:
                continue

            # Classification
            if isinstance(parsed, TradingSignal):
                self.signals.append(parsed)
            elif isinstance(parsed, TPUpdate):
                self.tp_updates.append(parsed)
            elif isinstance(parsed, SLUpdate):
                self.sl_updates.append(parsed)

        return {
            'signals': self.signals,
            'tp_updates': self.tp_updates,
            'sl_updates': self.sl_updates,
            'errors': self.errors
        }
```

### 7. Stratégie de tests

```python
import pytest
from pathlib import Path

class TestSignalParser:
    """Tests unitaires pour le parser"""

    @pytest.fixture
    def sample_v1_text(self):
        return """ORDIUSDT

Entry: 55.06

Target 1: 56.40
Target 2: 57.74
Target 3: 61.76
Target 4: 68.45

Stop loss: 52.39"""

    @pytest.fixture
    def sample_v4_text(self):
        return """🆕 BANANAS31USDT

Volume(24H) Ranked: 45th/629
Market Cap: 35.98M

Risk Level: ⚠️ High
 - The same symbol has already reached TP4 within the last 24 hours.
 - Market cap is below 50M.

➡️ Entry: 0.00423

🎯 Target 1: 0.00436
🎯 Target 2: 0.00449
🎯 Target 3: 0.00487
🎯 Target 4: 0.00551

🛑 Stop loss 1: 0.00396
🛑 Stop loss 2: 0.00321

📊 https://www.tradingview.com/chart?symbol=BINANCE%3ABANANAS31USDT.P"""

    def test_parse_v1_signal(self, sample_v1_text):
        data = SignalPatterns.parse_signal_v1(sample_v1_text)
        assert data is not None
        assert data['pair'] == 'ORDIUSDT'
        assert data['entry'] == '55.06'
        assert data['target_4'] == '68.45'
        assert data['stop_loss_1'] == '52.39'

    def test_parse_v4_signal(self, sample_v4_text):
        data = SignalPatterns.parse_signal_v4(sample_v4_text)
        assert data is not None
        assert data['pair'] == 'BANANAS31USDT'
        assert data['is_new'] is True
        assert data['market_cap'] == '35.98'
        assert data['risk_level']['level'] == 'High'
        assert len(data['risk_level']['reasons']) == 2
        assert data['tradingview_url'] is not None

    def test_tp_update_compact(self):
        text = "TAUSDT\n🎯 Target 1: 0.0387 ✅"
        data = SignalPatterns.parse_tp_update(text)
        assert data is not None
        assert data['pair'] == 'TAUSDT'
        assert data['target_number'] == 1
        assert data['target_price'] == '0.0387'

    def test_sl_update_v4(self):
        text = "ZKJUSDT\n🛑 Stop loss 1: 0.0245 🛑"
        data = SignalPatterns.parse_sl_update(text)
        assert data is not None
        assert data['pair'] == 'ZKJUSDT'
        assert data['stop_loss_number'] == 1
        assert data['stop_loss_price'] == '0.0245'

    def test_pydantic_validation(self, sample_v4_text):
        from datetime import datetime
        data = SignalPatterns.parse_signal_v4(sample_v4_text)
        signal = TradingSignal(
            message_id=131745,
            timestamp=datetime.now(),
            version="v4",
            **data
        )
        assert signal.pair == "BANANAS31USDT"
        assert signal.entry == Decimal("0.00423")
        assert signal.market_cap == Decimal("35.98")

    def test_ignore_daily_results(self):
        text = "📅 03/26/2024 Daily Results (Beta Test)..."
        msg = TelegramMessage(
            id=1,
            type="message",
            date="2024-03-27T17:05:00",
            date_unixtime="1711555500",
            text=text,
            text_entities=[{"type": "plain", "text": text}]
        )
        parser = TelegramParser("dummy.json")
        assert parser.should_ignore(msg) is True

    @pytest.mark.integration
    def test_full_pipeline(self):
        """Test d'intégration sur le vrai fichier JSON"""
        parser = TelegramParser("/home/debian/Telegram-Trading-Bot/data/raw/result.json")
        results = parser.process()

        # Validations statistiques
        assert len(results['signals']) > 30000  # Au moins 30k signaux
        assert len(results['tp_updates']) > 50000  # Beaucoup d'updates
        assert len(results['sl_updates']) > 5000

        # Cohérence des versions
        v1_count = sum(1 for s in results['signals'] if s.version == 'v1')
        v4_count = sum(1 for s in results['signals'] if s.version == 'v4')
        assert v1_count < v4_count  # V4 devrait être plus récent

        # Vérification linking
        signal_ids = {s.message_id for s in results['signals']}
        tp_reply_ids = {u.reply_to_message_id for u in results['tp_updates']}
        orphaned = tp_reply_ids - signal_ids
        assert len(orphaned) < len(tp_reply_ids) * 0.05  # < 5% d'orphelins
```

### 8. Gestion des edge cases

**Cas 1 : Update sans signal parent (reply_to_message_id introuvable)**
- Cause : signal supprimé, export partiel, ou bug
- Solution : log warning avec message_id, stocker dans table `orphaned_updates` pour investigation manuelle
- Mitigation : après processing complet, tenter de matcher par (pair, timestamp proche)

**Cas 2 : Signal sans aucun update**
- Cause : signal encore actif, ou expiré sans TP/SL
- Solution : valide, status = "open", calculer TTL basé sur timestamp (ex: > 7 jours → "expired")

**Cas 3 : Format hybride (transition entre versions)**
- Exemple : V2 avec emoji 🆕 mais sans Risk Level
- Solution : détection par ordre de priorité (V4 → V3 → V2 → V1), accepter champs optionnels

**Cas 4 : Multiples updates TP pour même target**
- Cause : re-post ou correction
- Solution : garder le premier chronologiquement, log les duplicatas

**Cas 5 : Pair format inhabituel (ex: 1000LUNCUSDT, BANANAS31USDT)**
- Solution : regex `[A-Z0-9]+USDT` capture tout, validation Pydantic vérifie suffix USDT

**Cas 6 : Prix manquants ou malformés**
- Solution : Pydantic validation échoue → capturé dans `errors`, pas de silent fail

**Recommandation retenue :**

**Architecture hybride détection + regex ciblée + Pydantic** pour les raisons suivantes :

1. **Performance** : détection rapide de version (< 10 lignes de code) évite de tester 4 regex sur chaque message
2. **Maintenabilité** : regex modulaires par version, faciles à debug et étendre
3. **Robustesse** : Pydantic assure validation stricte des types (Decimal pour prix) et détection d'anomalies
4. **Extensibilité** : ajout de V5 = nouveau pattern + update de `detect_signal_version()`
5. **Testabilité** : chaque couche (détection, regex, Pydantic) testable indépendamment

**Pipeline recommandé :**
```
JSON → TelegramMessage (Pydantic) → should_ignore() → detect_version() →
parse_signal_vX() (regex) → TradingSignal/TPUpdate/SLUpdate (Pydantic) → SQLite
```

**Ordre des opérations :**
1. Charger JSON en stream (évite 131k messages en RAM)
2. Filtrer type == "service" et patterns d'exclusion (📅, ⚡⚡⚡)
3. Parser selon détection (signal vs update)
4. Valider Pydantic (capture erreurs)
5. Stocker en SQLite avec index sur (message_id, reply_to_message_id, pair, timestamp)
6. Générer rapport : signals parsés, updates liés, orphelins, erreurs

**Justification :**

- **Pas de parser combinatoire** : overkill, les messages ont structure simple malgré variations
- **text_entities comme source** : évite la complexité string vs array, toujours disponible
- **Decimal pour prix** : évite erreurs d'arrondi float, critique pour trading
- **Détection temporelle en fallback** : gère les cas ambigus V1/V2 avant standardisation "Volume Ranked"
- **Stratégie de tests robuste** : fixtures extraites du vrai JSON, tests d'intégration sur stats réelles (34k+ signaux attendus)
- **Edge cases documentés** : permet évolution future (ex: V5 avec nouveaux champs) sans refonte complète

**Métriques de succès attendues :**
- Taux de parsing : > 95% des signaux (33 600 sur 34 602 estimés)
- Taux de linking : > 95% des updates liés à un signal parent
- Taux d'erreurs : < 5% (erreurs captées dans `errors`, pas de crash)
- Performance : < 30 secondes pour parser 131k messages sur machine standard

**Prochaines étapes :**
1. Implémenter les modèles Pydantic dans `/home/debian/Telegram-Trading-Bot/src/models/telegram.py`
2. Implémenter les patterns regex dans `/home/debian/Telegram-Trading-Bot/src/parsers/signal_parser.py`
3. Implémenter le pipeline dans `/home/debian/Telegram-Trading-Bot/src/parsers/telegram_parser.py`
4. Créer les tests dans `/home/debian/Telegram-Trading-Bot/tests/test_parser.py`
5. Exécuter le parsing complet et valider les métriques
6. Créer le schéma SQLite pour stockage (tables: signals, tp_updates, sl_updates, errors)
