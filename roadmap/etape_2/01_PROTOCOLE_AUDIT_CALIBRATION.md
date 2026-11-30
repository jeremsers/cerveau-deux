# Protocole d'Audit & Calibration — Étape 2 (`0 Mo VRAM`)

**Référence :** [00_BIBLE_ETAPE_2.md](00_BIBLE_ETAPE_2.md)  
**Règle de gouvernance :** Aucun sprint de l'Étape 2 n'est déclaré clos tant que sa porte d'audit (*Sprint Gate*) n'a pas exécuté le protocole déterministe ci-dessous et produit un rapport validé ainsi qu'un artefact `LATEST_HANDOFF.md` (`<= 150 Ko`).

---

## 1. Contraintes Matérielles & Herméticité

1. **`0 Mo VRAM` absolu :** toute la campagne d'audit et de calibration s'exécute exclusivement sur CPU (`bge-m3` ONNX CPU ou embedder déterministe figé). Aucune requête ne doit toucher Ollama, `llama-server` ou le GPU.
2. **Herméticité du coffre :** aucun script d'audit ne lit en écriture ni ne modifie `Vault_Data/` réel. Les extraits issus de `02_Concepts/` ou `beliefs` sont copiés et anonymisés dans un jeu de données figé dédié hors coffre.
3. **Confidentialité stricte :** les catégories `DRIVE_EXCLUDED_TOPICS` et `MCP_EXCLUDED_TOPICS` (`Sante_et_Pharmacologie`, `Introspection_et_Neuroatypie`, `Admin_Finance_et_Droit`) sont exclues de tout dataset de calibration et de tout `LATEST_HANDOFF.md`.

---

## 2. Hyperparamètres à Calibrer

| Hyperparamètre | Symbole | Valeur initiale | Plage OFAT recommandée | Pas | Effet principal observé |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `kappa` | $\kappa$ | `3.0` | `[1.0, 6.0]` | `0.5` | Gain de saturation de la projection bipolaire signée $s_k^{\text{brut}}$ |
| `unfold_variance_threshold` | $\tau_\sigma$ | `0.25` | `[0.10, 0.45]` | `0.05` | Seuil de variance interne $\sigma_Z^2$ déclenchant le dépliage d'un méta-axe $Z$ |
| `seam_margin_threshold` | $\tau_{\text{seam}}$ | `0.15` | `[0.05, 0.35]` | `0.05` | Largeur de zone de couture $|\Delta\theta| = |J_{\text{total}} - \theta_{\text{eff}}|$ |
| `satiety_impulse` | $\delta_{\text{sat}}$ | `0.30` | `[0.10, 0.60]` | `0.10` | Impulsion de satiété appliquée à un axe mobilisé sur un tour |
| `satiety_decay` | $\gamma_{\text{sat}}$ | `0.80` | `[0.50, 0.95]` | `0.05` | Facteur de persistance/décroissance de satiété d'un tour au suivant |
| `isomorphism_min_sim` | $\tau_{\text{iso}}$ | `0.72` | `[0.55, 0.90]` | `0.05` | Seuil cosinus minimal de validation d'un transfert isomorphe inter-branches |
| `hot_dissonance_delta` | $\tau_{\text{hot}}$ | `0.35` | `[0.20, 0.65]` | `0.05` | Écart minimal $|J_{\text{active}} - J_{\text{global}}|$ (à signes opposés) levant `hot_dissonance` |

*Paramètres de fond figés en Étape 2 (vérifiés par test d'invariance) :* budget $K_{\max} = 3$, décroissance temporelle $\lambda = 0.015\text{ j}^{-1}$, poids de saillance $(\alpha, \beta, \gamma) = (0.55, 0.25, 0.20)$.

---

## 3. Dataset Figé CPU

Le jeu de calibration est versionné par empreinte SHA-256 et composé de trois sous-ensembles complémentaires :

1. **Corpus Paires à Polarité Croisée (`polarity_pairs.jsonl`, $\ge 40$ paires) :**
   - Paires d'énoncés partageant $> 60\%$ de vocabulaire commun mais défendant des positions opposées (ex. validation vs réfutation d'un choix d'architecture, sobriété vs sur-optimisation).
   - Étiquettes de vérité terrain : `expected_sign ∈ {-1, +1}`, `axis_id`, `domain`.
2. **Séries Temporelles Synthétiques $t_1 \to t_2$ (`temporal_pivots.jsonl`, $\ge 15$ trajectoires) :**
   - Couples de `tree_snapshots` synthétiques contenant des pivots implantés sur des branches cibles, des branches contrôles stables, et des paires de branches portant une déformation isomorphe connue (plus des distracteurs lexicaux non isomorphes).
   - Étiquettes de vérité terrain : `pivoted_branches`, `expected_delta_sign`, `true_isomorphisms`, `false_isomorphism_traps`.
3. **Extraits Anonymisés `02_Concepts/` & `beliefs` (`vault_sample_anon.jsonl`) :**
   - Échantillon hors catégories sensibles reproduisant la densité réelle de la taxonomie fractale 3 niveaux (`macro_topic` / `sub_topic` / `entities`) et un `Profil_Cognitif.md` de référence avec sections manuelles protégées.

---

## 4. Protocole Expérimental : CRN, OFAT & Grille 2D

### 4.1 Exécution Déterministe à Graines Fixes (CRN)
- Toute comparaison entre deux configurations (baseline vs candidat, ou variation d'un hyperparamètre) utilise les **mêmes graines aléatoires** (*Common Random Numbers*, ex. `seeds = [101, 202, 303, 404, 505]`) et les mêmes cas d'entrée appariés.
- Reproductibilité requise : écart maximal entre deux exécutions identiques $\le 10^{-6}$ sur tous les scalaires.

### 4.2 Balayage OFAT (*One-Factor-at-a-Time*)
- Faire varier individuellement chacun des **7 hyperparamètres** sur sa plage définie en §2 en gardant les 6 autres à leur valeur nominale.
- Tracer la sensibilité de chaque sonde, repérer les plateaux de stabilité et identifier tout comportement chaotique ou effondrement de métrique.

### 4.3 Grille 2D sur Couples Critiques
- Exécuter une grille 2D complète sur les couples à forte interaction :
  1. **Couple principal :** `kappa × seam_margin_threshold` (impact direct sur le ratio détection de couture / bruit sur la Sonde 1 et la Sonde 2).
  2. **Couple secondaire :** `unfold_variance_threshold × satiety_impulse` (impact sur la fréquence de dépliage et la couverture d'angles morts sous $K \le 3$).
  3. **Couple différentiel :** `isomorphism_min_sim × hot_dissonance_delta` (compromis rappel / faux positifs sur les Sondes 3 & 4).
- Retenir le point de fonctionnement appartenant au **plateau de Pareto le plus large** (jamais un pic isolé sur-ajusté).

---

## 5. Les 5 Sondes Obligatoires & Seuils de Validation (Gates)

| # | Sonde obligatoire | Ce qu'elle mesure | Métrique cible (Gate PASS) | Sprints concernés |
| :-: | :--- | :--- | :--- | :---: |
| **S1** | **Polarité croisée** | Capacité à distinguer accord vs contradiction sur vocabulaire partagé malgré l'anisotropie cosinus | Précision de signe $\ge 90\%$ sur `polarity_pairs.jsonl` ; séparation moyenne $\overline{s^+} - \overline{s^-} \ge 0.60$ | Sprint 2, 4 |
| **S2** | **Stabilité $K \le 3$ & réduction d'entropie résiduelle** | Respect strict du plafond $K \le 3$ à chaque niveau (replié et déplié) et réduction d'entropie/variance résiduelle après dépliage conditionnel | `0` violation de $K \le 3$ (`100%` conforme) ; réduction d'entropie/variance interne $\ge 25\%$ sur méta-axes dépliés ; couverture d'angles morts accrue sous satiété | Sprint 2, 4 |
| **S3** | **Précision / rappel du delta $t_1 \to t_2$** | Détection des vraies déformations de branches entre `tree_snapshots` ($t_1 \to t_2$) sans faux positifs sur les branches stables | Précision $\ge 85\%$, Rappel $\ge 85\%$ ($F_1 \ge 0.85$) sur `temporal_pivots.jsonl` | Sprint 1 (socle), 3, 4 |
| **S4** | **Taux de faux positifs d'isomorphisme** | Capacité à projeter $\hat{\Delta}_B$ sur $B' \neq B$ sans confondre simple proximité thématique et vrai transfert de couture | Taux de faux positifs (FPR) $< 15\%$ et rappel sur vrais isomorphismes $\ge 70\%$ | Sprint 3, 4 |
| **S5** | **Effet anti-hystérésis sur `Profil_Cognitif.md`** | Injection déterministe du bloc `[Dérives & Coutures Actives (Top-3)]` reflétant un pivot récent sans écraser les sections manuelles et sans fuite de catégorie exclue | `100%` détection du pivot récent dans le bloc ; `0` altération des sections manuelles ; `0` fuite `DRIVE_EXCLUDED_TOPICS` | Sprint 4 |

### Drapeaux de Triage Mécanique (Bloquant en cas d'occurrence non justifiée)
- `K_BUDGET_EXCEEDED` : plus de 3 axes exposés à un niveau donné.
- `VRAM_ALLOCATION_DETECTED` : appel GPU/Ollama détecté durant une passe CPU.
- `VAULT_MUTATION_DETECTED` : différence d'instantané sur `Vault_Data/` réel avant/après exécution.
- `PRIVACY_TOPIC_LEAK` : présence d'un topic exclu dans un bloc compilé Drive/MCP/Handoff.
- `UNCLOSED_THOUGHT` / `TRUNCATED_SENTENCE` / `QUOTE_LEAK` : défaut structurel du projecteur de transmission ou d'une sortie GBNF.

---

## 6. Livrables d'Audit & Format `LATEST_HANDOFF.md` (`<= 150 Ko`)

Chaque dossier `roadmap/etape_2/sprint_XX_.../audit/` contient :
1. `AUDIT_PLAN.md` — périmètre exact, sondes actives, commandes CPU et critères Go/No-Go du sprint.
2. `RESULTS_TEMPLATE.md` — grille standardisée à remplir à l'issue du sprint.
3. `LATEST_HANDOFF.md` (généré lors de l'exécution de l'audit du sprint) — artefact unique plafonné à **`<= 150 Ko` (`<= 153 600` octets)** contenant :
   - En-tête de traçabilité (sprint, commit, version dataset SHA-256, empreinte `0 Mo VRAM`, latences CPU p50/p95).
   - Tableau des 5 sondes (statut PASS/FAIL/N.A. + deltas vs baseline).
   - Synthèse OFAT & point de fonctionnement retenu de la grille 2D.
   - Compteur des drapeaux de triage mécanique.
   - **Duels qualitatifs appariés** (baseline RAG plat vs Compilateur Topologique sur 5 cas représentatifs, sans troncature au milieu d'une phrase ni d'un tableau).
   - Décision de passage au sprint suivant (**GO / NO-GO** + actions correctives éventuelles).
