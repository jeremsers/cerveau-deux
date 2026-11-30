# Sprint 3 — Moteur Différentiel (Micro/Macro-Parallaxe), Isomorphisme & Transmission GBNF

*   **Dossier :** `roadmap/etape_2/sprint_03_moteur_differentiel_isomorphisme/`
*   **Référence Bible :** [00_BIBLE_ETAPE_2.md](../00_BIBLE_ETAPE_2.md) (§2.3 Étages 6 & 7)
*   **Protocole d'audit :** [01_PROTOCOLE_AUDIT_CALIBRATION.md](../01_PROTOCOLE_AUDIT_CALIBRATION.md)
*   **Contrainte matérielle :** `0 Mo VRAM` sur le chemin critique de compilation (latence bout-en-bout des 7 étages `< 50 ms` sur CPU).

## Objectif du Sprint
Doter le compilateur d'un véritable **Moteur Différentiel multi-échelle** et d'un étage de transmission propre sans troncature :
1. Calculer la **micro-parallaxe de session** ($\Delta P_{\text{session}}$ entre $S(T)$ et $S(T-1)$) pour repérer pivots immédiats, revirements de polarité et angles morts.
2. Calculer la **macro-parallaxe longitudinale** ($\Delta P_{t_1 \to t_2}$) à partir de `tree_snapshots` pour isoler le vecteur de transformation $\vec{\Delta}_B = \vec{c}_B(t_2) - \vec{c}_B(t_1)$ (altérité intra-individuelle).
3. Projeter $\hat{\Delta}_B$ sur les autres branches via LanceDB pur CPU pour détecter les **transferts par isomorphisme** ($\text{Iso}(B \to B') \ge \tau_{\text{iso}}$).
4. Assembler le paquet compilé via le **Projecteur de Transmission** (`ContextTransmissionProjector`) sans guillemets parasites ni troncature de phrase, et verrouiller les sorties structurées en aval par **grammaires GBNF** + budget additif.

## Tickets du Sprint (4)

| ID | Ticket | Dépendances | Statut |
| :--- | :--- | :--- | :---: |
| `S3_T01` | [Micro-parallaxe de session ($\Delta P_{\text{session}}$, pivots & angles morts)](tickets/S3_T01_micro_parallaxe_session.md) | `S2_T03`, `S2_T04` | `planned` |
| `S3_T02` | [Macro-parallaxe longitudinale ($\Delta P_{t_1 \to t_2}$ sur `tree_snapshots`)](tickets/S3_T02_macro_parallaxe_tree_snapshots.md) | `S1_T03`, `S2_T01` | `planned` |
| `S3_T03` | [Transfert par isomorphisme inter-branches sur LanceDB CPU](tickets/S3_T03_transfert_isomorphisme_inter_branches.md) | `S3_T02` | `planned` |
| `S3_T04` | [Projecteur de transmission & grammaires GBNF anti-troncature](tickets/S3_T04_projecteur_transmission_gbnf.md) | `S2_T04`, `S3_T01`, `S3_T02`, `S3_T03` | `planned` |

## Porte d'Audit (Sprint Gate)
* Plan détaillé : [audit/AUDIT_PLAN.md](audit/AUDIT_PLAN.md)
* Gabarit de résultats : [audit/RESULTS_TEMPLATE.md](audit/RESULTS_TEMPLATE.md)
* Critères Go/No-Go clés : **Sonde 3** ($F_1 \ge 0.85$ sur delta $t_1 \to t_2$), **Sonde 4** (taux de faux positifs isomorphisme `< 15%`), latence complète `< 50 ms` CPU, `0` drapeau `TRUNCATED_SENTENCE`/`QUOTE_LEAK`/`UNCLOSED_THOUGHT`, `0 Mo VRAM`.
