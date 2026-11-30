# Plan d'Audit — Sprint 3 (`sprint_03_moteur_differentiel_isomorphisme`)

**Gate de sortie :** passage vers `sprint_04_integration_v096_audit`  
**Référence protocole :** [01_PROTOCOLE_AUDIT_CALIBRATION.md](../../01_PROTOCOLE_AUDIT_CALIBRATION.md)

## 1. Périmètre Audité
- `S3_T01` : Micro-parallaxe de session ($\Delta P_{\text{session}}$, pivots & angles morts).
- `S3_T02` : Macro-parallaxe longitudinale ($\Delta P_{t_1 \to t_2}$ sur `tree_snapshots`).
- `S3_T03` : Transfert par isomorphisme inter-branches ($\text{Iso}(B \to B')$ sur LanceDB CPU).
- `S3_T04` : Projecteur de transmission (`CompiledCognitiveFrame` → bloc d'en-tête compact), GBNF, budget additif et split `thought`/`reply`.

## 2. Sondes & Campagnes Exécutées (`0 Mo VRAM`)
1. **Sonde 3 (Précision / rappel du delta $t_1 \to t_2$)** sur `temporal_pivots.jsonl` (15 trajectoires synthétiques, graines CRN `[101..105]`).
2. **Sonde 4 (Taux de faux positifs d'isomorphisme)** sur paires isomorphes vraies + `false_isomorphism_traps` (distracteurs lexicaux).
3. **OFAT sur `isomorphism_min_sim ∈ [0.55, 0.90]`** et **grille 2D `isomorphism_min_sim × hot_dissonance_delta`**.
4. **Contrôle mécanique transmission/GBNF :** batterie de 100 payloads variés (vérification `TRUNCATED_SENTENCE = 0`, `QUOTE_LEAK = 0`, `UNCLOSED_THOUGHT` détecté sur 100 % des sorties malformées).
5. **Benchmark latence bout-en-bout CPU :** Étages 1 à 7 complets sur 200 requêtes (`p50`, `p95`).

## 3. Critères Go / No-Go

| Critère | Seuil Gate PASS | Bloquant ? |
| :--- | :--- | :---: |
| Sonde 3 — Delta $t_1 \to t_2$ | Précision $\ge 85\%$, Rappel $\ge 85\%$ ($F_1 \ge 0.85$) | Oui |
| Sonde 4 — Faux positifs isomorphisme | FPR `< 15%` et Rappel $\ge 70\%$ | Oui |
| Latence bout-en-bout 7 étages CPU (p95) | `< 50 ms` | Oui |
| Triage transmission (`TRUNCATED`, `QUOTE_LEAK`) | `0` défaut sur cas nominaux | Oui |
| Détection `UNCLOSED_THOUGHT` | `100%` sur sorties tronquées simulées | Oui |
| Non-régression Sondes 1 & 2 | PASS maintenu | Oui |
| Empreinte VRAM & intégrité `Vault_Data/` | `0 Mo VRAM`, `0` mutation coffre | Oui |
| Export `LATEST_HANDOFF.md` Sprint 3 | Présent et `<= 150 Ko` | Oui |
