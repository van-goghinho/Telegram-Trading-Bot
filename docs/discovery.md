# Discovery — FAQ Projet

## Session 1 — 2026-02-08

### Q1 : As-tu déjà un export JSON de l'historique du canal Telegram ? Si oui, avec quel outil ?
**R :** Oui, export via Telegram Desktop. Échantillon à fournir.

### Q2 : Les signaux sont-ils exclusivement LONG, ou le canal envoie aussi des SHORT ?
**R :** Exclusivement LONG d'après observation. À vérifier dans l'historique JSON.

### Q3 : Quand un message de signal est édité pour ajouter un TP/SL atteint, est-ce modifié in-place ou remplacé ?
**R :** Le message original reste intact. Les TP/SL atteints sont signalés par de **nouveaux messages en reply** au signal original. Cela simplifie le parsing : on peut relier les updates via le `reply_to_msg_id`.

### Q4 : Quelle stratégie d'allocation par trade ?
**R :** Pourcentage du portefeuille, entre 0.5% et 2% max (à affiner). Sorties sur TP/SL par pourcentage de la position (à déterminer). Pas de montant fixe.

### Q5 : Comment gérer l'entrée pour le backtest ?
**R :** Entrée au prix exact du signal ("Entry"). Les TP/SL sont calibrés pour ce prix précis.

### Q6 : Quel SL utiliser par défaut ?
**R :** SL1 uniquement. Priorité à la préservation du capital, surtout avec de nombreuses positions simultanées.

### Q7 : Compte Binance Futures existant ?
**R :** Pas encore de compte. Contrainte réglementaire : citoyen français (Binance a des restrictions pour les résidents FR sur les produits dérivés — à investiguer dans research.md).

### Q8 : Quel levier maximum ?
**R :** Pas de levier pour commencer (1x). Le canal ne donne pas d'indication de levier. On validera d'abord la fiabilité des signaux.

### Q9 : Budget de trading prévu ?
**R :** Non déterminé. Sera décidé après validation de la fiabilité des signaux via backtest.

### Q10 : Préférences de déploiement et monitoring ?
**R :** VPS OVH Gravelines pour le bot live. Alertes via un canal Telegram dédié au projet. Dashboard envisagé plus tard.

---

## Session 2 — 2026-02-08 — Questions de suivi

### Q11 : Peux-tu fournir un extrait du JSON exporté par Telegram Desktop ?
**R :** Fichier complet déposé dans `data/raw/result.json` (86 Mo, 131 749 messages, 26 mois d'historique : déc 2023 → fév 2026). Canal : "CryptoBigStar VIP Signal" (ID: 2051092635).

### Q12 : Le canal envoie-t-il d'autres types de messages que signal/TP/SL ?
**R :** Oui. Types de messages identifiés :
- **Signaux d'ouverture** (à parser)
- **Updates TP/SL** en reply (à parser)
- **Daily Results** (à ignorer ou exploiter pour validation croisée)
- **Warnings** de mouvements rapides appelant à la prudence (à ignorer)
- Canaux connexes : **Momentum Scanner**, **Price Alert**, **News Feed** (hors scope pour l'instant)

### Q13 : Un signal peut-il rester sans conclusion (ni TP ni SL) ?
**R :** Normalement non. À vérifier empiriquement dans l'historique. Prévoir une gestion des signaux "orphelins" (timeout ou clôture manuelle).

### Q14 : Restrictions Binance pour résidents FR ? Ouvert aux alternatives ?
**R :** Ouvert aux alternatives. **Préférence marquée pour un DEX** plutôt qu'un CEX comme Binance Futures. Cela impacte significativement l'architecture du bot live (smart contracts, wallets, gas fees, latence). À investiguer dans research.md.

---

## Session 3 — 2026-02-08 — Analyse du JSON

### Q15 : Fichier JSON déposé ?
**R :** Oui. `data/raw/result.json` — 131 749 messages, 26 mois.

### Q16 : Préférence DEX ?
**R :** Hyperliquid privilégié pour ses performances et attractivité. Ouvert à d'autres options.

### Q17 : Les Daily Results contiennent-ils des stats exploitables ?
**R :** Oui — format riche avec TP1-4 par paire, SL par paire, running, totaux (Total Signals, Hitted Take-Profits, Hitted Stop-Losses). Parfait pour validation croisée du backtest.

### Q18 : Combien d'historique ?
**R :** 26 mois (déc 2023 → fév 2026). Statistiquement robuste.

### Q19 : Signaux multiples sur même paire ?
**R :** Oui, confirmé par l'analyse. Le canal avertit même : "The same symbol has already reached TP4 within the last 24 hours".

### Findings clés de l'analyse JSON

**Évolution du format des signaux :**
- **V1 (déc 2023 - jan 2024)** : format simple, 1 seul SL, pas d'emojis, texte brut
- **V2 (jan 2024+)** : ajout Volume Ranked, 2 SLs (`Stop loss 1:`, `Stop loss 2:`)
- **V3 (mai 2024+)** : ajout 🆕, Risk Level (🟢/⚠️/🟡)
- **V4 (déc 2025+)** : ajout Market Cap, emojis partout (➡️🎯🛑📊), lien TradingView, photo chart

**Format des updates TP (corrigé) :**
- Ancien format : copie intégrale du signal avec ✅ ajoutés
- Nouveau format (compact) : `PAIR\n🎯 Target N: prix ✅` (seulement les lignes atteintes)

**Format des updates SL :** `PAIR\n\nStop loss 1: prix 🛑` (ou `🛑 Stop loss 1: prix 🛑`)

**Champ `text`** : peut être string OU tableau (quand liens/mentions présents). Parser doit gérer les deux.

**68 634 messages édités** — les éditions existent mais n'impactent pas le linking (les updates sont des messages séparés en reply).

---

## Session 4 — 2026-02-08 — Questions finales & clôture Discovery

### Q20 : Gestion des positions multiples sur une même paire
**R utilisateur :** Option B exclue (trop coûteux). Option C envisageable si position en profit, sinon non. Option A la plus probable.
**Consensus retenu : Option A (ignorer le nouveau signal si un signal est déjà actif sur la paire).** Raisons :
- Simplicité d'implémentation et de raisonnement
- Pas de risque de "reset" inutile (fermer un profit pour reprendre un risque SL complet)
- Le backtest trackera un indicateur "signaux ignorés (doublon actif)" pour évaluer le coût d'opportunité
- Si le backtest montre qu'on rate trop de bons trades, on affinera la règle

### Q21 : Scope temporel du backtest
**R :** 6 mois minimum, 12 mois maximum. ~9 000-15 000 signaux estimés sur 6 mois (50-80 signaux/jour). Statistiquement très robuste. Extensible si résultats prometteurs.

---

## Résumé des décisions fondatrices

| Décision | Choix |
|---|---|
| Direction | LONG uniquement (à vérifier) |
| Entrée | Prix exact du signal |
| Stop Loss | SL1 uniquement |
| Allocation | % du portefeuille (0.5%-2%, à affiner) |
| Sorties TP | % de la position par palier (à déterminer) |
| Doublons même paire | Option A — ignorer si signal actif |
| Levier | 1x (pas de levier initial) |
| Exchange cible | DEX — Hyperliquid privilégié |
| Scope backtest | 6-12 derniers mois |
| Déploiement | VPS OVH Gravelines |
| Alertes | Canal Telegram dédié |
| Linking signal→update | Via `reply_to_message_id` |

**Phase Discovery : COMPLÉTÉE.**
