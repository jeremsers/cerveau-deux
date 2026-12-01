# Rundown d'Audit Automatisé — Sprint 03 (`sprint_03_moteur_differentiel_isomorphisme`)

- **Sprint :** Sprint 3 — Moteur Différentiel (Micro/Macro-Parallaxe), Isomorphisme & Transmission GBNF
- **Date d'exécution (UTC) :** `2026-12-01T02:15:23+00:00`
- **Commit SHA :** `990c1b9`
- **Graines CRN :** `[101, 202, 303, 404, 505]`
- **Mode matériel :** `0 Mo VRAM` (`OLLAMA_BASE_URL=http://127.0.0.1:9`)
- **Verdict Gate Sprint 03 :** **`GO`**

## 1. Tableau des Critères Gate (Cible vs Mesuré)

| Vérification | Cible | Mesuré | Bloquant | Statut |
| :--- | :--- | :--- | :---: | :---: |
| Empreinte VRAM (`0 Mo VRAM`) | 0 Mo (`OLLAMA_BASE_URL=http://127.0.0.1:9`) | 0 Mo (CPU pur) | Oui | **PASS** |
| Intégrité `Vault_Data/` réel (avant/après) | 0 fichier modifié | 0 différence(s) | Oui | **PASS** |
| Frontières Monorepo (`scripts/check_boundaries.py`) | 0 violation | 0 violation | Oui | **PASS** |
| Analyse statique (`pyflakes` périmètre sprint) | 0 warning / 0 erreur | 0 warning | Oui | **PASS** |
| Suite `pytest` (sprint + non-régression) | 100% passed, 0 failed | 34 passed in 9.67s | Oui | **PASS** |
| Micro-parallaxe de session (`S3_T01`, pivots & angles morts) | pivot + reversal + blind_spot (< 1 ms) | pivot=True, rev=['ax1'], blind=['ax_blind'] (0.011 ms) | Oui | **PASS** |
| Sonde 3 — Delta longitudinal t1 -> t2 (18 traj. × 5 CRN) | P>=85% / R>=85% / F1>=0.85 / 50 br < 10 ms | min P=100.0%, R=100.0%, F1=1.00, signe=100.0%, p50=6.98 ms / p95=8.71 ms (fuites=0) | Oui | **PASS** |
| Sonde 4 — Isomorphisme inter-branches (18 traj. × 5 CRN) | FPR<15% / R>=70% / preuves>=90% / p95<15 ms | max FPR=0.0%, min R=100.0%, preuves=100.0%, p50=0.20 ms / p95=0.51 ms (fuites=0) | Oui | **PASS** |
| Calibration OFAT `isomorphism_min_sim` & Grille 2D `iso × hot` | Courbe non plate & Pareto >= 0.85 | non_plat=True / opt=(tau=0.72, hot=0.5, Pareto=1.00) | Oui | **PASS** |
| Triage mécanique transmission (`100` payloads : `TRUNCATED`, `QUOTE_LEAK`, `PRIVACY`) | 0 défaut / iso<=3 / <=max_chars | trunc=0, quote=0, priv=0, iso_cap=0 | Oui | **PASS** |
| Grammaires GBNF, budget additif & détection `UNCLOSED_THOUGHT` | GBNF OK / 100% UNCLOSED_THOUGHT | gbnf=True, unclosed=100% (FP=0), budget K1/K3 OK | Oui | **PASS** |
| Latence bout-en-bout 7 étages CPU (`200` requêtes, p95) | < 50 ms (p95) | p50=1.00 ms / p95=2.15 ms | Oui | **PASS** |
| Non-régression Sondes 1 & 2 (polarité croisée & plafond K <= 3) | S1 PASS & S2 PASS | S1 acc=100.0%, sép=2.00 / S2 viol=0, réd.var=94.1% | Oui | **PASS** |

## 2. Drapeaux de Triage Mécanique

| Drapeau | Occurrences | Statut |
| :--- | :---: | :---: |
| `VRAM_ALLOCATION_DETECTED` | `0` | OK |
| `VAULT_MUTATION_DETECTED` | `0` | OK |
| `BOUNDARY_VIOLATIONS` | `0` | OK |
| `PYFLAKES_ISSUES` | `0` | OK |
| `MISSING_SPRINT_TESTS` | `0` | OK |

## 3. Statut des Tickets du Sprint

| Ticket | Statut | Titre |
| :--- | :---: | :--- |
| `S3_T01` | `done` | Micro-parallaxe de session (Delta P_session entre S(T) et S(T-1), pivots et angles morts) |
| `S3_T02` | `done` | Macro-parallaxe longitudinale (Delta P t1 -> t2 sur tree_snapshots) |
| `S3_T03` | `done` | Transfert par isomorphisme inter-branches via LanceDB CPU (Iso(B -> B')) |
| `S3_T04` | `done` | Projecteur de transmission (CompiledCognitiveFrame -> contexte compact) et grammaires GBNF anti-troncature |

## 4. Résumé Exécution `pytest`

- Résultat : `34 passed in 9.67s`
- Concaténation complète des tests et logs : `SPRINT_03_TESTS_CONCAT.md`
- Synthèse externe plafonnée (`<= 150 Ko`) : `LATEST_HANDOFF.md`
