# Sprint 2 — Compression Récursive d'Axes, Budget $K \le 3$, Satiété & Coutures

*   **Dossier :** `roadmap/etape_2/sprint_02_compression_recursive_k3/`
*   **Référence Bible :** [00_BIBLE_ETAPE_2.md](../00_BIBLE_ETAPE_2.md) (§2.3 Étages 1 à 5)
*   **Protocole d'audit :** [01_PROTOCOLE_AUDIT_CALIBRATION.md](../01_PROTOCOLE_AUDIT_CALIBRATION.md)
*   **Contrainte matérielle :** `0 Mo VRAM`, latence cumulée Étages 1–5 `< 35 ms` sur CPU.

## Objectif du Sprint
Implémenter le cœur mathématique CPU du Compilateur de Contexte Topologique (Étages 1 à 5) :
1. Résoudre l'anisotropie cosinus via la **projection bipolaire hiérarchique** ($s_k^{\text{brut}}$) sur `bge-m3` CPU.
2. Agréger les sous-axes en **méta-axes** $\Phi(Z) = (\mu_Z, \sigma_Z^2)$, calculer la résolution située $I_{\text{eff}}$ (régime $K \in \{1, 2, 3\}$) et appliquer le **dépliage conditionnel** sous plafond strict $K \le 3$.
3. Introduire la pondération contextuelle, la **mécanique de satiété** (`satiety_impulse`, `satiety_decay`) et la sélection du sous-espace actif $S(T)$.
4. Calculer l'**intégrale duale** $J_{\text{total}}$, détecter les **dissonances à chaud** (`hot_dissonance_delta`) et qualifier les **portes de décision & zones de couture** ($|\Delta\theta| \le \tau_{\text{seam}}$).

## Tickets du Sprint (4)

| ID | Ticket | Dépendances | Statut |
| :--- | :--- | :--- | :---: |
| `S2_T01` | [Projection bipolaire hiérarchique (`bge-m3` CPU)](tickets/S2_T01_projection_bipolaire_hierarchique.md) | `S1_T01`, `S1_T02` | `planned` |
| `S2_T02` | [Méta-axes $(\mu_Z, \sigma_Z^2)$, résolution $I_{\text{eff}}$ & dépliage conditionnel sous $K \le 3$](tickets/S2_T02_meta_axes_variance_depliage_k3.md) | `S2_T01` | `planned` |
| `S2_T03` | [Mécanique de satiété, pondération contextuelle & sous-espace actif $S(T)$](tickets/S2_T03_satiete_sous_espace_actif.md) | `S2_T01`, `S2_T02` | `planned` |
| `S2_T04` | [Intégrale duale, dissonance à chaud & portes de décision / zones de couture](tickets/S2_T04_integrale_duale_dissonance_coutures.md) | `S2_T02`, `S2_T03` | `planned` |

## Porte d'Audit (Sprint Gate)
* Plan détaillé : [audit/AUDIT_PLAN.md](audit/AUDIT_PLAN.md)
* Gabarit de résultats : [audit/RESULTS_TEMPLATE.md](audit/RESULTS_TEMPLATE.md)
* Critères Go/No-Go clés : **Sonde 1** (polarité croisée $\ge 90\%$) et **Sonde 2** (`0` violation $K \le 3$, réduction variance $\ge 25\%$) PASS, OFAT préliminaire sur `kappa`, `unfold_variance_threshold`, `seam_margin_threshold`, `satiety_impulse`, `satiety_decay`, `hot_dissonance_delta`, latence `< 35 ms` CPU, `0 Mo VRAM`.
