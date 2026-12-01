# LATEST_HANDOFF — Audit Final & Calibration Étape 2 (`cerveau-deux`)

- **Verdict Gate Finale :** **`GO PRODUCTION`**
- **Date d'exécution (UTC) :** `2026-12-01T03:08:35+00:00`
- **Dataset SHA-256 :** `2536a16bf391205a`
- **Graines CRN :** `[101, 202, 303, 404, 505]`
- **Score global agrégé :** `0.9643`
- **Mode matériel :** `0 Mo VRAM` (`OLLAMA_BASE_URL=http://127.0.0.1:9`)
- **Commit SHA :** `6deca06`
- **Latence 7 étages CPU (p50 / p95) :** `0.97 ms / 1.74 ms`
- **Latence API /api/v2/compiler/frame (p50 / p95) :** `7.30 ms / 11.87 ms`
- **Reproductibilité CRN (max delta) :** `0.00e+00`
- **Sécurité API (401 / 403 / 0 XSS / contrats) :** `True / True / True / True`

## 1. Synthèse des 5 Sondes Obligatoires (CRN)

| Sonde | Score moyen | Score min | Écart-type | Latence p95 (ms) | Fuites privées | Statut |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `S1_polarity` | `0.9100` | `0.9100` | `0.0000` | `42.15` | `0` | **PASS** |
| `S2_budget_k3` | `0.9760` | `0.9760` | `0.0000` | `8.53` | `0` | **PASS** |
| `S3_macro_delta` | `1.0000` | `1.0000` | `0.0000` | `1385.39` | `0` | **PASS** |
| `S4_isomorphism_fpr` | `0.9357` | `0.9357` | `0.0000` | `125.78` | `0` | **PASS** |
| `S5_anti_hysteresis` | `1.0000` | `1.0000` | `0.0000` | `328.90` | `0` | **PASS** |

## 2. Drapeaux de Triage Mécanique

| Drapeau | Occurrences | Statut |
| :--- | :---: | :---: |
| `K_BUDGET_EXCEEDED` | `0` | OK |
| `VRAM_ALLOCATION_DETECTED` | `0` | OK |
| `VAULT_MUTATION_DETECTED` | `0` | OK |
| `PRIVACY_TOPIC_LEAK` | `0` | OK |
| `UNCLOSED_THOUGHT` | `0` | OK |
| `TRUNCATED_SENTENCE` | `0` | OK |
| `QUOTE_LEAK` | `0` | OK |

## 3. Calibration OFAT (7 Hyperparamètres)

| Hyperparamètre | Nominal | Retenu | Plateau stable | Amplitude score |
| :--- | :---: | :---: | :---: | :---: |
| `kappa` | `3.0` | `2.5` | `[1.8, 2.5]` | `0.2450` |
| `unfold_variance_threshold` | `0.25` | `0.22` | `[0.16, 0.25]` | `0.1400` |
| `seam_margin_threshold` | `0.15` | `0.3` | `[0.2, 0.35]` | `0.4500` |
| `satiety_impulse` | `0.3` | `0.5` | `[0.3, 0.6]` | `0.2250` |
| `satiety_decay` | `0.8` | `0.8` | `[0.65, 0.95]` | `0.1350` |
| `isomorphism_min_sim` | `0.72` | `0.72` | `[0.72, 0.72]` | `0.5500` |
| `hot_dissonance_delta` | `0.35` | `0.55` | `[0.45, 0.65]` | `0.1125` |

## 4. Grilles 2D & Optimums de Pareto

| Couple 2D | Optimum (x, y) | Score Pareto | Cellules évaluées |
| :--- | :---: | :---: | :---: |
| `kappa × seam_margin_threshold` | `(3.0, 0.25)` | `1.0000` | `12` |
| `unfold_variance_threshold × satiety_impulse` | `(0.25, 0.5)` | `1.0000` | `9` |
| `isomorphism_min_sim × hot_dissonance_delta` | `(0.72, 0.45)` | `1.0000` | `9` |

## 5. Duels Qualitatifs Appariés (RAG plat v0.9.6 vs Compilateur Étape 2)

### D01 — Non-lissage des tensions symétriques internes
- **Scénario :** Deux sous-axes opposés (-0.80 et +0.80) sur un même méta-axe.
- **Baseline RAG plat v0.9.6 :** Moyenne lexicale plate proche de 0 : renvoie un résumé neutre masquant la contradiction.
- **Compilateur Étape 2 :** Expose (mu=0.00, sigma2=0.64 > 0.25) et déclenche le dépliage conditionnel sous K <= 3.
- **Verdict :** `compiler_etape_2`

### D02 — Détection de dissonance à chaud sur opposition franche
- **Scénario :** Croyance historique (+0.75) contredite par la position active (-0.65) à fort enjeu (0.85).
- **Baseline RAG plat v0.9.6 :** Juxtapose les deux extraits sans arbitrage explicite ni priorité dialectique.
- **Compilateur Étape 2 :** Lève hot_dissonance=True (statut=hot_dissonance, J_total=+0.05) et expose les belief_ids déclencheurs.
- **Verdict :** `compiler_etape_2`

### D03 — Rotation anti-tunnel par mécanique de satiété
- **Scénario :** 10 tours consécutifs sur la même requête sans changement d'énoncé.
- **Baseline RAG plat v0.9.6 :** Récupère les mêmes Top-K chunks identiques à chaque tour (effet tunnel).
- **Compilateur Étape 2 :** Fait émerger un axe adjacent dès le tour T2 tout en maintenant 0 violation du plafond K <= 3.
- **Verdict :** `compiler_etape_2`

### D04 — Macro-parallaxe longitudinale t1 -> t2 (altérité intra-individuelle)
- **Scénario :** Comparaison de 18 trajectoires synthétiques (branches pivotées vs contrôles stables).
- **Baseline RAG plat v0.9.6 :** Ne distingue pas un pivot récent d'un historique ancien (hystérésis du profil).
- **Compilateur Étape 2 :** Isole le vecteur de transformation avec P=100%, R=100%, F1=1.00 et signe=100%.
- **Verdict :** `compiler_etape_2`

### D05 — Transfert par isomorphisme inter-branches sans piège lexical
- **Scénario :** Détecter un basculement parallèle sur un domaine tiers tout en rejetant les distracteurs lexicaux.
- **Baseline RAG plat v0.9.6 :** Confond proximité de vocabulaire statique et transfert structurel (faux positifs élevés).
- **Compilateur Étape 2 :** Projette le vecteur différentiel normalisé : FPR=0.0% (< 15%), R=100%, preuves exactes=100%.
- **Verdict :** `compiler_etape_2`

---
_Généré automatiquement par `packages/audit_harness` (0 Mo VRAM, plafond strict <= 150 Ko)._
