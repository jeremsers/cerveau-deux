# Plan d'Audit — Sprint 2 (`sprint_02_compression_recursive_k3`)

**Gate de sortie :** passage vers `sprint_03_moteur_differentiel_isomorphisme`  
**Référence protocole :** [01_PROTOCOLE_AUDIT_CALIBRATION.md](../../01_PROTOCOLE_AUDIT_CALIBRATION.md)

## 1. Périmètre Audité
- `S2_T01` : Projection bipolaire hiérarchique (`bge-m3` CPU, formule $s_k^{\text{brut}}$).
- `S2_T02` : Méta-axes $(\mu_Z, \sigma_Z^2)$, résolution située $I_{\text{eff}}$ ($K \in \{1, 2, 3\}$), dépliage conditionnel sous $K \le 3$.
- `S2_T03` : Pondération contextuelle, satiété (`satiety_impulse`, `satiety_decay`) et sélection de $S(T)$.
- `S2_T04` : Intégrale duale $J_{\text{total}}$, dissonance à chaud (`hot_dissonance_delta`) et zones de couture (`seam_margin_threshold`).

## 2. Sondes & Campagnes Exécutées (`0 Mo VRAM`)
1. **Sonde 1 (Polarité croisée)** sur `polarity_pairs.jsonl` ($\ge 40$ paires, graines CRN `[101..105]`).
2. **Sonde 2 (Plafond $K \le 3$ & entropie résiduelle)** sur arborescence complète (16 macro-topics / 34 sous-domaines) + simulation 10 tours de satiété.
3. **OFAT préliminaire (6 paramètres) :** `kappa`, `unfold_variance_threshold`, `seam_margin_threshold`, `satiety_impulse`, `satiety_decay`, `hot_dissonance_delta`.
4. **Grille 2D critique :** `kappa × seam_margin_threshold` + `unfold_variance_threshold × satiety_impulse`.
5. **Benchmark latence CPU :** 200 compilations Étages 1–5 enchaînées (`p50`, `p95`).

## 3. Critères Go / No-Go

| Critère | Seuil Gate PASS | Bloquant ? |
| :--- | :--- | :---: |
| Sonde 1 — Précision polarité croisée | $\ge 90\%$ et séparation $\overline{s^+} - \overline{s^-} \ge 0.60$ | Oui |
| Sonde 2 — Respect strict $K \le 3$ | `0` violation (`K_BUDGET_EXCEEDED = 0`) | Oui |
| Sonde 2 — Réduction variance après dépliage | $\ge 25\%$ sur méta-axes dépliés | Oui |
| Détection `hot_dissonance` sur oppositions franches | Rappel $\ge 90\%$ sans lissage silencieux | Oui |
| Latence CPU Étages 1–5 (p95) | `< 35 ms` | Oui |
| Empreinte VRAM & intégrité `Vault_Data/` | `0 Mo VRAM`, `0` mutation coffre | Oui |
| Export `LATEST_HANDOFF.md` Sprint 2 | Présent et `<= 150 Ko` | Oui |
