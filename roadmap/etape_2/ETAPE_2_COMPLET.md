# Étape 2 — Dossier Complet Concaténé (Bible, Protocole, 4 Sprints, 14 Tickets & Audits)

*Généré automatiquement à partir des 28 fichiers de `roadmap/etape_2/` (hors `references/`).*

## Sommaire des fichiers concaténés

01. `00_BIBLE_ETAPE_2.md`
02. `01_PROTOCOLE_AUDIT_CALIBRATION.md`
03. `sprint_01_socle_snapshots/README.md`
04. `sprint_01_socle_snapshots/tickets/S1_T01_socle_cpu_contrats_partages.md`
05. `sprint_01_socle_snapshots/tickets/S1_T02_migration_sqlite_v15_tree_snapshots.md`
06. `sprint_01_socle_snapshots/tickets/S1_T03_generateur_snapshots_taxonomiques.md`
07. `sprint_01_socle_snapshots/audit/AUDIT_PLAN.md`
08. `sprint_01_socle_snapshots/audit/RESULTS_TEMPLATE.md`
09. `sprint_02_compression_recursive_k3/README.md`
10. `sprint_02_compression_recursive_k3/tickets/S2_T01_projection_bipolaire_hierarchique.md`
11. `sprint_02_compression_recursive_k3/tickets/S2_T02_meta_axes_variance_depliage_k3.md`
12. `sprint_02_compression_recursive_k3/tickets/S2_T03_satiete_sous_espace_actif.md`
13. `sprint_02_compression_recursive_k3/tickets/S2_T04_integrale_duale_dissonance_coutures.md`
14. `sprint_02_compression_recursive_k3/audit/AUDIT_PLAN.md`
15. `sprint_02_compression_recursive_k3/audit/RESULTS_TEMPLATE.md`
16. `sprint_03_moteur_differentiel_isomorphisme/README.md`
17. `sprint_03_moteur_differentiel_isomorphisme/tickets/S3_T01_micro_parallaxe_session.md`
18. `sprint_03_moteur_differentiel_isomorphisme/tickets/S3_T02_macro_parallaxe_tree_snapshots.md`
19. `sprint_03_moteur_differentiel_isomorphisme/tickets/S3_T03_transfert_isomorphisme_inter_branches.md`
20. `sprint_03_moteur_differentiel_isomorphisme/tickets/S3_T04_projecteur_transmission_gbnf.md`
21. `sprint_03_moteur_differentiel_isomorphisme/audit/AUDIT_PLAN.md`
22. `sprint_03_moteur_differentiel_isomorphisme/audit/RESULTS_TEMPLATE.md`
23. `sprint_04_integration_v096_audit/README.md`
24. `sprint_04_integration_v096_audit/tickets/S4_T01_branchement_socratic_engine_drive_compiler.md`
25. `sprint_04_integration_v096_audit/tickets/S4_T02_endpoints_fastapi_vue_coutures_web_gui.md`
26. `sprint_04_integration_v096_audit/tickets/S4_T03_harnais_audit_calibration_handoff.md`
27. `sprint_04_integration_v096_audit/audit/AUDIT_PLAN.md`
28. `sprint_04_integration_v096_audit/audit/RESULTS_TEMPLATE.md`

---

<!-- FILE 01/28: roadmap/etape_2/00_BIBLE_ETAPE_2.md -->

> **Fichier `01/28` :** `roadmap/etape_2/00_BIBLE_ETAPE_2.md`

# Bible de l'Étape 2 — Compilateur de Contexte Topologique, Moteur Différentiel & Calibration

*   **Projet :** Exocortex (`cerveau-deux` / Architecture Monorepo)
*   **Socle de référence :** `cerveau-deux v0.9.6` (Taxonomie fractale 3 niveaux, `beliefs`, `socratic_engine.py`, `graph_defragmenter.py`, `drive_compiler.py`, Command Center FastAPI `src/web_gui/`)
*   **Statut :** Document directeur de référence — Étape 2
*   **Contrainte matérielle absolue :** `0 Mo VRAM` sur le chemin critique de compilation (100 % CPU, algèbre linéaire légère sur vecteurs `bge-m3`, SQLite + LanceDB)
*   **Documents sources archivés :** [bible_de_l_tape_2_compilateur_cognitif_diff_rentiel.md](references/bible_de_l_tape_2_compilateur_cognitif_diff_rentiel.md) · [concept_technologique_et_fonctionnel_compilateur_de_contexte_topologique_pour_exocortex_architecture_monorepo.md](references/concept_technologique_et_fonctionnel_compilateur_de_contexte_topologique_pour_exocortex_architecture_monorepo.md)

---

## 1. Thèse Centrale : Dépasser le RAG Plat

Un RAG vectoriel classique (découpage naïf, top-$N$ cosinus, concaténation brute) échoue sur quatre plans structurels :

1. **Anisotropie du cosinus et cécité pragmatique :** deux textes partageant le même lexique mais défendant des thèses opposées obtiennent des scores cosinus proches ; le retrieval confond thème commun et polarité.
2. **Pourrissement de contexte (*context rot*) :** l'injection de blocs bruts hétérogènes dilue l'attention du modèle local et augmente les hallucinations de synthèse.
3. **Amnésie de trajectoire et hystérésis du profil :** un retrieval statique ne distingue pas un axe saturé d'un angle mort jamais mobilisé, ne mesure pas la déformation d'un axiome entre $t_1$ et $t_2$, et un `Profil_Cognitif.md` figé lisse les pivots récents.
4. **Budget cognitif fixe :** le système consomme le même budget d'inférence quel que soit le niveau de conflit ou d'ambiguïté de la requête.

Le **Compilateur de Contexte Topologique** remplace la recherche plate par une **compilation déterministe sur CPU (`0 Mo VRAM`)** avant toute génération (`gemma-4` via `llama-server` ou `ollama_client`) : il projette l'état et la requête dans un espace structuré, calcule les tensions et le delta temporel ($t_1 \to t_2$), ajuste dynamiquement $K \in \{1, 2, 3\}$ et émet un paquet de contexte compact et non ambigu.

### Les Cinq Invariants Architecturaux
1. **Zéro VRAM (`0 Mo VRAM`) :** aucun appel LLM durant le pipeline de compilation ; exécution pur CPU sur vecteurs `bge-m3`, SQLite et LanceDB.
2. **Budget cognitif strict ($K \le 3$) :** à tout niveau de profondeur de l'arbre, au plus $K \le 3$ axes actifs sont exposés simultanément.
3. **Compression récursive sans lissage :** chaque méta-axe transporte le couple $(\mu_Z, \sigma_Z^2)$ (polarité agrégée, variance interne) pour qu'une tension enfouie ne soit jamais neutralisée par une moyenne.
4. **Parallaxe multi-échelle & isomorphisme :** différentiel calculé à chaud ($\Delta P_{\text{session}}$), à froid ($\Delta P_{t_1 \to t_2}$ sur `tree_snapshots`), puis projeté transversalement ($\text{Iso}(B \to B')$).
5. **Confidentialité & isolation hermétique :** respect strict de `DRIVE_EXCLUDED_TOPICS` et `MCP_EXCLUDED_TOPICS`, isolation des données (`data/exocortex/` vs `data/rpg/`), et aucune écriture dans `Vault_Data/` réel pendant les tests.

---

## 2. Architecture Fonctionnelle de l'Exocortex (Étape 2)

### 2.1 Couche 1 — Ingestion Asynchrone & Télémétrie Cognitive
* **Sources existantes (`v0.9.6`) :** démon Win32 (`telemetry_daemon.py`), extension MV3 + récepteur (`browser_telemetry_receiver.py`), mémos vocaux (`voice_ingestor.py`), Takeout (`takeout_ingestor.py`), logs sociaux (`social_ingestor.py`), commits Git (`git_ide_probe.py` / `git_history.py`), taxonomie fractale 3 niveaux (`macro_topic` $\to$ `sub_topic` $\to$ `entities`) et défragmentation (`graph_defragmenter.py`).
* **Règle de sobriété :** aucune ré-indexation globale bloquante ; traitement incrémental et respect strict de `VRAM_STRICT_ABORT_FREE_GB` (`8.0` Go par défaut) et du verrou `vram.lock`.

### 2.2 Couche 2 — Mémoire Hybride & Snapshots d'Actualisation
* **Obsidian (`Vault_Data/`) :** source de vérité humaine (`00_Meta/`, `01_Episodique/`, `02_Concepts/`, `04_Sources/`).
* **LanceDB (`bge-m3` sur CPU, `0 Mo VRAM`) :** géométrie sémantique dense des concepts, des sources et des ancres bipolaires.
* **SQLite (`telemetry.db`, migration `v15`) :** graphe d'adjacence typé (`contredit`, `dépend_de`, `prolonge`, `bloque`), croyances (`beliefs`), métriques de satiété/parallaxe et tables de snapshots temporels (`snapshot_runs`, `tree_snapshots`, `cognitive_axes`, `seams_log`).
* **Table `tree_snapshots` :** fige périodiquement l'état de l'arbre taxonomique (centroïdes `bge-m3` par `macro_topic` et `sub_topic`, polarités moyennes et variances par axe, compteurs d'entités et croyances) pour matérialiser le « toi à $t_1$ » face au « toi à $t_2$ » en pur CPU (`< 2 s` par snapshot, `< 500 Ko`).

#### Schéma SQLite Cible (Migration v15)

```sql
-- 1. En-tête des snapshots temporels
CREATE TABLE IF NOT EXISTS snapshot_runs (
    snapshot_id     TEXT PRIMARY KEY,          -- ex: "snap_2026_W48"
    created_at      TIMESTAMP NOT NULL,
    trigger_type    TEXT NOT NULL,             -- 'weekly' | 'consolidation' | 'manual'
    total_beliefs   INTEGER NOT NULL,
    notes           TEXT
);

-- 2. État de l'arbre d'actualisation à l'instant t
CREATE TABLE IF NOT EXISTS tree_snapshots (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    snapshot_id     TEXT NOT NULL REFERENCES snapshot_runs(snapshot_id),
    node_level      INTEGER NOT NULL,          -- 1 = macro_topic, 2 = sub_topic
    node_path       TEXT NOT NULL,             -- ex: "IA_et_LLM_Local/RAG_et_VectorDB"
    centroid_bge_m3 BLOB NOT NULL,             -- vecteur float32 compressé (1024 dims)
    polarity_map    JSON NOT NULL,             -- {"axis_id": {"mu": 0.42, "var": 0.18}, ...}
    belief_count    INTEGER NOT NULL,
    entity_count    INTEGER NOT NULL DEFAULT 0,
    cohesion_score  REAL NOT NULL,             -- cosinus moyen des croyances vs centroïde
    UNIQUE(snapshot_id, node_path)
);

-- 3. Définition hiérarchique des axes bipolaires
CREATE TABLE IF NOT EXISTS cognitive_axes (
    axis_id         TEXT PRIMARY KEY,
    parent_axis_id  TEXT REFERENCES cognitive_axes(axis_id), -- NULL si méta-axe (Niveau 1)
    short_label     TEXT NOT NULL,             -- 3 à 5 mots propres, sans guillemets littéraux
    label_pole_neg  TEXT NOT NULL,             -- Pôle -1
    label_pole_pos  TEXT NOT NULL,             -- Pôle +1
    anchor_neg_vec  BLOB NOT NULL,             -- Vecteur bge-m3 du pôle -1
    anchor_pos_vec  BLOB NOT NULL,             -- Vecteur bge-m3 du pôle +1
    linked_node     TEXT,                      -- Optionnel : ancrage macro_topic/sub_topic
    is_active       BOOLEAN DEFAULT 1
);

-- 4. Journal des coutures, dissonances et transferts isomorphes
CREATE TABLE IF NOT EXISTS seams_log (
    seam_id         TEXT PRIMARY KEY,
    detected_at     TIMESTAMP NOT NULL,
    seam_type       TEXT NOT NULL,             -- 'micro_parallax' | 'macro_delta' | 'isomorphism' | 'hot_dissonance'
    source_branch   TEXT NOT NULL,
    target_branch   TEXT,                      -- renseigné pour 'isomorphism'
    axis_id         TEXT REFERENCES cognitive_axes(axis_id),
    delta_theta     REAL NOT NULL,             -- amplitude de la couture / rupture angulaire
    evidence_ids    JSON NOT NULL,             -- IDs des beliefs / notes déclencheurs
    status          TEXT DEFAULT 'open'        -- 'open' | 'acknowledged' | 'resolved'
);

-- 5. Graphe d'adjacence typé (extension 1-2 sauts sur arêtes causales/décisionnelles)
CREATE TABLE IF NOT EXISTS knowledge_edges (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    source_id       TEXT NOT NULL,
    target_id       TEXT NOT NULL,
    edge_type       TEXT NOT NULL,             -- 'contredit' | 'depend_de' | 'prolonge' | 'bloque'
    weight          REAL NOT NULL DEFAULT 1.0,
    created_at      TIMESTAMP NOT NULL,
    UNIQUE(source_id, target_id, edge_type)
);
```

### 2.3 Couche 3 — Le Compilateur de Contexte Topologique (7 Étages + Compression Récursive)

1. **Étage 1 — Projection Bipolaire Hiérarchique (`bge-m3` CPU) :**
   Chaque axe possède une paire d'ancres $(e_k^+, e_k^-)$ et un `short_label` court (3 à 5 mots) :
   $$s_k^{\text{brut}} = \text{clip}\Big(\kappa \cdot \big(\cos(x, e_k^+) - \cos(x, e_k^-)\big),\ -1,\ +1\Big)$$
   Les sous-axes $(Y, A)$ se replient dans un méta-axe parent $Z$ caractérisé par le couple $\Phi(Z) = (\mu_Z, \sigma_Z^2)$ (polarité agrégée et variance interne révélant une tension cachée).

2. **Étage 2 — Résolution Située & Budget Cognitif ($I_{\text{eff}}$) :**
   À partir de la résonance Top-3 (limite de Halford) et de la charge courante (conflits, dispersion télémétrique, ambiguïté), calcul de $I_{\text{eff}} \in [0, 1]$ fixant le régime $K \in \{1, 2, 3\}$ :
   * $K = 1$ : direct / basse friction (`thinking_budget = 0`, retrieval minimal) ;
   * $K = 2$ : croisé / analytique (2 axes en tension, réflexion modérée) ;
   * $K = 3$ : arbitrage profond + graphe étendu (1–2 sauts sur arêtes typées).

3. **Étage 3 — Dépliage Conditionnel & Satiété sur le Sous-Espace Actif $S(T)$ :**
   Sélection d'au plus $K \le 3$ axes actifs au niveau courant ; pondération contextuelle des croyances $w_i(T) = \alpha \cdot \cos(\vec{v}_{b_i}, \vec{v}_{S(T)}) + \beta \cdot e^{-\lambda(T - t_i)} + \gamma \cdot \text{freq}(b_i)$ ; un méta-axe $Z$ n'est déplié vers $(Y, A)$ que si $\sigma_Z^2 > \tau_\sigma$ (`unfold_variance_threshold`) ou si sa proximité d'une couture franchit le seuil, tandis que la satiété (`satiety_impulse`, `satiety_decay`) fait émerger les angles adjacents non explorés.

4. **Étage 4 — Intégrale Duale & Dissonance à Chaud :**
   Confrontation du fond historique ($J_{\text{global}}$, filtré par domaine) et de l'état focalisé courant ($J_{\text{active}}$) :
   $$J_{\text{total}} = (1 - \lambda_{\text{eff}}) \cdot J_{\text{global}} + \lambda_{\text{eff}} \cdot J_{\text{active}}$$
   Une opposition de signe franche dépassant `hot_dissonance_delta` lève un drapeau de **dissonance à chaud** à expliciter plutôt qu'à lisser.

5. **Étage 5 — Porte de Décision & Zones de Couture :**
   Comparaison de $J_{\text{total}}$ au seuil effectif $\theta_{\text{eff}}$ ; une faible marge $|\Delta\theta| = |J_{\text{total}} - \theta_{\text{eff}}| \le \tau_{\text{seam}}$ (`seam_margin_threshold`) signale une **couture** (zone de friction ou d'incertitude) exposant les conditions de bascule.

6. **Étage 6 — Moteur Différentiel (Micro-Parallaxe, Macro-Parallaxe & Isomorphisme) :**
   * **Micro-parallaxe ($\Delta P_{\text{session}}$) :** déplacement entre $S(T)$ et $S(T-1)$ (pivots immédiats et angles morts).
   * **Macro-parallaxe ($\Delta P_{t_1 \to t_2}$) :** comparaison entre deux `tree_snapshots` pour extraire le vecteur de transformation $\vec{\Delta}_B = \vec{c}_B(t_2) - \vec{c}_B(t_1)$ et $\Delta\mu_a = \mu_a(t_2) - \mu_a(t_1)$ sur une branche donnée (altérité intra-individuelle).
   * **Transfert par isomorphisme :** projection de $\hat{\Delta}_B = \vec{\Delta}_B / \|\vec{\Delta}_B\|_2$ sur les branches voisines $B' \neq B$ via LanceDB ($\text{Iso}(B \to B') = \cos(\hat{\Delta}_B, \vec{\Delta}_{B'}^{\text{récent}}) \ge \tau_{\text{iso}}$) pour repérer les coutures analogues encore implicites ailleurs dans le coffre.

7. **Étage 7 — Projecteur de Transmission & Grammaires GBNF :**
   Assemblage du `CompiledCognitiveFrame` en un bloc d'en-tête compact, syntaxiquement propre (`short_label` sans guillemets littéraux, zéro troncature en milieu de phrase), avec sorties structurées verrouillées par grammaire **GBNF** et budget additif (`max_tokens_total = reply_max_tokens + thinking_budget`) lorsque requis en aval.

### 2.4 Couche 4 — Exécution, Interfaces & Audit / Calibration
* **Interfaces `v0.9.6` :** Command Center Web FastAPI (`src/api/server.py`, `src/web_gui/`) comme **interface principale unique** (dépréciation définitive de `ui_streamlit/`), `socratic_engine.py` (`challenge_idea` v2 branché sur les coutures/deltas), `drive_compiler.py` (bloc dynamique `[Dérives & Coutures Actives (Top-3)]` anti-hystérésis) et serveur MCP (`MCP_EXCLUDED_TOPICS` / `DRIVE_EXCLUDED_TOPICS` strictement respectés).
* **Procédure d'Audit & Calibration (Gate par Sprint) :** voir le protocole complet dans [01_PROTOCOLE_AUDIT_CALIBRATION.md](01_PROTOCOLE_AUDIT_CALIBRATION.md).

---

## 3. Architecture Monorepo & Plan de Sprints Étape 2

### Règles de Dépendances Monorepo
* **Graphe strictement unidirectionnel :**
  $$\texttt{apps/*} \longrightarrow \texttt{packages/audit\_harness} \longrightarrow \texttt{packages/cognitive\_core} \longrightarrow \texttt{packages/schemas}$$
  Aucun import croisé entre `apps/exocortex` et `apps/rpg_engine`.
* **Isolation des données :** `data/exocortex/` (ou `Vault_Data/` existant) vs `data/rpg/`.
* **Jalons M0 $\to$ M3 :** stabiliser le socle cognitif (`M0`), extraire `packages/` (`M1`), greffer `cerveau-deux` en `apps/exocortex` (`M2`), activer le Compilateur de Contexte Topologique et les sondes d'audit (`M3`).

### Cartographie des 4 Sprints & 14 Tickets de l'Étape 2

| Sprint | Dossier | Tickets | Gate d'Audit |
| :--- | :--- | :---: | :--- |
| **Sprint 1** | [sprint_01_socle_snapshots/](sprint_01_socle_snapshots/README.md) | `S1_T01` → `S1_T03` (3) | Snapshot `< 2 s` CPU, `< 500 Ko`, `0 Mo VRAM`, migration v15 idempotente |
| **Sprint 2** | [sprint_02_compression_recursive_k3/](sprint_02_compression_recursive_k3/README.md) | `S2_T01` → `S2_T04` (4) | Sondes 1 & 2 vertes, plafond $K \le 3$ invariant, latence Étages 1–5 `< 35 ms` CPU |
| **Sprint 3** | [sprint_03_moteur_differentiel_isomorphisme/](sprint_03_moteur_differentiel_isomorphisme/README.md) | `S3_T01` → `S3_T04` (4) | Sondes 3 & 4 vertes (FP isomorphisme `< 15%`), latence bout-en-bout `< 50 ms` CPU, 0 troncature GBNF |
| **Sprint 4** | [sprint_04_integration_v096_audit/](sprint_04_integration_v096_audit/README.md) | `S4_T01` → `S4_T03` (3) | 5 sondes vertes (dont Sonde 5 anti-hystérésis), OFAT + grille 2D complets, `LATEST_HANDOFF.md <= 150 Ko` |


---

<!-- FILE 02/28: roadmap/etape_2/01_PROTOCOLE_AUDIT_CALIBRATION.md -->

> **Fichier `02/28` :** `roadmap/etape_2/01_PROTOCOLE_AUDIT_CALIBRATION.md`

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


---

<!-- FILE 03/28: roadmap/etape_2/sprint_01_socle_snapshots/README.md -->

> **Fichier `03/28` :** `roadmap/etape_2/sprint_01_socle_snapshots/README.md`

# Sprint 1 — Socle CPU (`0 Mo VRAM`), Contrats & Snapshots Taxonomiques (`tree_snapshots`)

*   **Dossier :** `roadmap/etape_2/sprint_01_socle_snapshots/`
*   **Référence Bible :** [00_BIBLE_ETAPE_2.md](../00_BIBLE_ETAPE_2.md) (§2.2, §3)
*   **Protocole d'audit :** [01_PROTOCOLE_AUDIT_CALIBRATION.md](../01_PROTOCOLE_AUDIT_CALIBRATION.md)
*   **Contrainte matérielle :** `0 Mo VRAM` strict sur l'ensemble du périmètre Sprint 1.

## Objectif du Sprint
Poser les fondations isolées de l'Étape 2 sans perturber la production `v0.9.6` :
1. Définir les contrats de données partagés (`CompiledCognitiveFrame`, axes bipolaires, hyperparamètres, snapshots) et le socle d'embeddings pur CPU (`bge-m3` CPU + mode mock déterministe).
2. Faire évoluer le schéma SQLite de `v14` vers **`v15`** de manière strictement additive et idempotente (`snapshot_runs`, `tree_snapshots`, `cognitive_axes`, `seams_log`, `knowledge_edges`).
3. Implémenter le générateur de snapshots taxonomiques ($t_1 \to t_2$) et le brancher en fin de cycle de `graph_defragmenter.py` / `taxonomy_consolidator.py` pour figer l'arbre d'actualisation en `< 2 s` CPU (`< 500 Ko` par snapshot).

## Tickets du Sprint (3)

| ID | Ticket | Dépendances | Statut |
| :--- | :--- | :--- | :---: |
| `S1_T01` | [Socle CPU (`0 Mo VRAM`) & contrats partagés](tickets/S1_T01_socle_cpu_contrats_partages.md) | — | `planned` |
| `S1_T02` | [Migration SQLite v15 (`tree_snapshots`, `cognitive_axes`, `seams_log`, `knowledge_edges`)](tickets/S1_T02_migration_sqlite_v15_tree_snapshots.md) | `S1_T01` | `planned` |
| `S1_T03` | [Générateur de snapshots taxonomiques ($t_1 \to t_2$) & hooks de capture](tickets/S1_T03_generateur_snapshots_taxonomiques.md) | `S1_T01`, `S1_T02` | `planned` |

## Porte d'Audit (Sprint Gate)
* Plan détaillé : [audit/AUDIT_PLAN.md](audit/AUDIT_PLAN.md)
* Gabarit de résultats : [audit/RESULTS_TEMPLATE.md](audit/RESULTS_TEMPLATE.md)
* Critères Go/No-Go clés : migration `v14 → v15` sans perte, snapshot complet `< 2 s` sur CPU et `< 500 Ko`, `0 Mo VRAM`, suite `pytest` existante + nouveaux tests 100 % verts sans modification de `Vault_Data/`.


---

<!-- FILE 04/28: roadmap/etape_2/sprint_01_socle_snapshots/tickets/S1_T01_socle_cpu_contrats_partages.md -->

> **Fichier `04/28` :** `roadmap/etape_2/sprint_01_socle_snapshots/tickets/S1_T01_socle_cpu_contrats_partages.md`

---
ticket_id: "S1_T01"
sprint: "sprint_01_socle_snapshots"
epic: "Socle CPU & Contrats Partagés"
title: "Préparation socle CPU (0 Mo VRAM) & contrats Pydantic partagés"
status: "planned"
priority: "P0"
complexity: "M"
depends_on: []
target_modules:
  - "packages/schemas/"
  - "packages/memory_topology/embedding_bridge.py"
  - "scripts/check_boundaries.py"
vram_budget: "0 Mo VRAM"
---

# S1_T01 — Préparation socle CPU (`0 Mo VRAM`) & contrats partagés

## 1. Objectif
Établir le socle logiciel isolé de l'Étape 2 garantissant l'invariant `0 Mo VRAM` et l'unicité des structures de données échangées entre stockage, compilateur topologique, API FastAPI et harnais d'audit. Fournir un pont d'embeddings `bge-m3` pur CPU (1024 dimensions normalisées L2) couplé à un mode mock déterministe pour les tests rapides et reproductibles.

## 2. Contrats & Signatures

### 2.1 Contrats Pydantic v2 (`packages/schemas/contracts.py`)
```python
class CompilerHyperparams(BaseModel):
    budget_k_max: int = Field(default=3, ge=1, le=3)
    kappa: float = Field(default=3.0, gt=0.0)
    unfold_variance_threshold: float = Field(default=0.25, ge=0.0, le=1.0)
    seam_margin_threshold: float = Field(default=0.15, ge=0.0, le=1.0)
    satiety_impulse: float = Field(default=0.30, ge=0.0, le=1.0)
    satiety_decay: float = Field(default=0.80, gt=0.0, lt=1.0)
    isomorphism_min_sim: float = Field(default=0.72, ge=0.0, le=1.0)
    hot_dissonance_delta: float = Field(default=0.35, ge=0.0, le=2.0)
    time_decay_lambda: float = Field(default=0.015, ge=0.0)
    weight_alpha: float = 0.55
    weight_beta: float = 0.25
    weight_gamma: float = 0.20

class BipolarAxisSpec(BaseModel):
    axis_id: str
    parent_axis_id: Optional[str] = None
    short_label: str  # 3 à 5 mots, sans guillemets littéraux
    label_pole_neg: str
    label_pole_pos: str
    linked_node: Optional[str] = None
    is_active: bool = True

class AxisProjectionState(BaseModel):
    axis_id: str
    level: Literal[1, 2]
    mu: float  # [-1, +1]
    variance: float  # >= 0
    delta_theta: float
    unfolded: bool = False
    children: List["AxisProjectionState"] = Field(default_factory=list)

class CompiledCognitiveFrame(BaseModel):
    schema_version: str = "2.0.0"
    frame_id: str
    timestamp: datetime
    active_branch: str
    budget_k: Literal[1, 2, 3]
    i_eff: float
    active_axes: List[AxisProjectionState]  # len <= 3 strictement validé
    hot_dissonance: bool = False
    is_seam: bool = False
    differential: Dict[str, Any] = Field(default_factory=dict)
    evidence_belief_ids: List[str] = Field(default_factory=list)
```

### 2.2 Interface Embedding CPU (`packages/memory_topology/embedding_bridge.py`)
```python
class EmbeddingBridge(Protocol):
    dim: int  # 1024
    def embed_one(self, text: str) -> np.ndarray: ...  # shape (1024,), float32, L2-norm == 1
    def embed_batch(self, texts: Sequence[str]) -> np.ndarray: ...  # shape (N, 1024)

class OnnxBgeM3Bridge: ...          # Runtime onnxruntime CPUExecutionProvider uniquement
class DeterministicMockBridge: ...  # Vecteurs déterministes seedés pour tests & calibration CPU
```

### 2.3 Vérificateur de frontières (`scripts/check_boundaries.py`)
```python
def verify_import_boundaries(repo_root: Path) -> List[str]: ...
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** `OnnxBgeM3Bridge` force explicitement `providers=["CPUExecutionProvider"]` ; aucun import de `pynvml`, `torch.cuda` ou appel Ollama/GPU.
- **Confidentialité :** les contrats de sortie prévoient explicitement le champ `excluded_topics_applied: bool` ; aucune donnée sensible n'est sérialisée par défaut dans les logs de debug.
- **Herméticité tests :** zéro lecture/écriture sur `Vault_Data/` réel ; exécution de `check_boundaries.py` intégrée à `pytest`.
- **Frontières Monorepo :** `packages/schemas` n'a aucune dépendance vers `apps/*` ni vers `src/`.

## 4. Critères d'Acceptation
- [ ] Tous les modèles Pydantic v2 valident les bornes (`len(active_axes) <= 3`, `budget_k ∈ {1, 2, 3}`, `short_label` sans guillemets littéraux) et supportent l'aller-retour JSON exact.
- [ ] `DeterministicMockBridge` produit des vecteurs `float32` (1024 dims, norme L2 = `1.0 ± 1e-5`) strictement reproductibles à graine fixe.
- [ ] `OnnxBgeM3Bridge` charge le modèle sur CPU seul sans allocation VRAM et échoue proprement avec un message explicite si le fichier ONNX local est absent.
- [ ] `scripts/check_boundaries.py` rejette tout import `packages/* → apps/*` ou croisé entre verticales.
- [ ] Suite unitaire dédiée verte en `< 3 s` CPU sans modifier `Vault_Data/`.

## 5. Critères de Sortie pour l'Audit
- Preuve de `0 Mo VRAM` consignée dans `sprint_01_socle_snapshots/audit/RESULTS_TEMPLATE.md`.
- `verify_import_boundaries` renvoie `[]` (0 violation).
- Contrat `CompiledCognitiveFrame` conforme au schéma JSON de la Bible §5.1.


---

<!-- FILE 05/28: roadmap/etape_2/sprint_01_socle_snapshots/tickets/S1_T02_migration_sqlite_v15_tree_snapshots.md -->

> **Fichier `05/28` :** `roadmap/etape_2/sprint_01_socle_snapshots/tickets/S1_T02_migration_sqlite_v15_tree_snapshots.md`

---
ticket_id: "S1_T02"
sprint: "sprint_01_socle_snapshots"
epic: "Persistance Temporelle SQLite"
title: "Migration SQLite v15 : snapshot_runs, tree_snapshots, cognitive_axes, seams_log et knowledge_edges"
status: "planned"
priority: "P0"
complexity: "M"
depends_on:
  - "S1_T01"
target_modules:
  - "src/database/db_manager.py"
  - "packages/memory_topology/sqlite_graph.py"
vram_budget: "0 Mo VRAM"
---

# S1_T02 — Migration SQLite v15 (`tree_snapshots` & tables topologiques)

## 1. Objectif
Étendre le schéma versionné SQLite WAL (`PRAGMA user_version`) de la version `v14` (`cerveau-deux v0.9.6`) vers la version **`v15`** afin de persister les snapshots d'actualisation de l'arbre taxonomique (`snapshot_runs`, `tree_snapshots`), la hiérarchie d'axes bipolaires (`cognitive_axes`), le journal des coutures (`seams_log`) et le graphe d'adjacence typé (`knowledge_edges`).

## 2. Contrats & Signatures

### 2.1 Tables ajoutées en Migration v15
- `snapshot_runs(snapshot_id PK, created_at, trigger_type, total_beliefs, notes)`
- `tree_snapshots(id PK, snapshot_id FK, node_level, node_path, centroid_bge_m3 BLOB, polarity_map JSON, belief_count, entity_count, cohesion_score, UNIQUE(snapshot_id, node_path))`
- `cognitive_axes(axis_id PK, parent_axis_id FK, short_label, label_pole_neg, label_pole_pos, anchor_neg_vec BLOB, anchor_pos_vec BLOB, linked_node, is_active)`
- `seams_log(seam_id PK, detected_at, seam_type, source_branch, target_branch, axis_id FK, delta_theta, evidence_ids JSON, status)`
- `knowledge_edges(id PK, source_id, target_id, edge_type, weight, created_at, UNIQUE(source_id, target_id, edge_type))`
- Index de performance sur `(tree_snapshots.node_path, tree_snapshots.snapshot_id)`, `(seams_log.status, seams_log.detected_at)`, `(knowledge_edges.source_id, knowledge_edges.edge_type)`.

### 2.2 Méthodes d'accès (`packages/memory_topology/sqlite_graph.py` / `DBManager`)
```python
def apply_migration_v15(conn: sqlite3.Connection) -> None: ...
def pack_vector_f32(vec: np.ndarray) -> bytes: ...        # zlib(float32[1024])
def unpack_vector_f32(blob: bytes) -> np.ndarray: ...     # shape (1024,), float32
def upsert_knowledge_edge(self, source_id: str, target_id: str, edge_type: EdgeType, weight: float = 1.0) -> None: ...
def get_typed_neighbors(self, seed_ids: Sequence[str], max_hops: int = 2, edge_types: Optional[Sequence[str]] = None) -> List[Dict[str, Any]]: ...
def insert_seam_event(self, seam: SeamEventRecord) -> str: ...
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** migration et sérialisation vectorielle pur CPU (`numpy` + `zlib` + `sqlite3`).
- **Aucune perte de données :** migration strictement additive ; les 24 tables existantes de `v14` (ainsi que leurs données et contraintes) restent intactes ; idempotence garantie si rejouée sur une base déjà en `v15`.
- **Confidentialité :** les opérations de lecture/export filtrées excluent les branches appartenant à `DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS` sur demande.
- **Herméticité tests :** tous les tests de migration tournent sur des bases SQLite temporaires créées à la volée (copies synthétiques `v13` et `v14`), jamais sur `Vault_Data/_System_Buffer/telemetry.db`.

## 4. Critères d'Acceptation
- [ ] Une base neuve s'initialise directement en `PRAGMA user_version = 15` avec les 29 tables.
- [ ] Une base synthétique `v13` et une base `v14` migrent sans erreur vers `v15` en préservant 100 % des lignes préexistantes.
- [ ] `pack_vector_f32` / `unpack_vector_f32` garantit une erreur de reconstruction `< 1e-6` et une taille compressée `<= 4,5 Ko` par vecteur `1024-float32`.
- [ ] `get_typed_neighbors` supporte 1 et 2 sauts sur arêtes typées (`contredit`, `depend_de`, `prolonge`, `bloque`) avec protection anti-cycles.
- [ ] Les contraintes `CHECK` / `UNIQUE` / `FOREIGN KEY` rejettent les `trigger_type`, `seam_type` et `edge_type` invalides.

## 5. Critères de Sortie pour l'Audit
- Mesure de la taille réelle d'une ligne `tree_snapshots` (objectif `< 500 Ko` pour 100 nœuds complets).
- Vérification de l'absence de régression sur les tests `test_v051` à `test_v096` liés au schéma SQLite.


---

<!-- FILE 06/28: roadmap/etape_2/sprint_01_socle_snapshots/tickets/S1_T03_generateur_snapshots_taxonomiques.md -->

> **Fichier `06/28` :** `roadmap/etape_2/sprint_01_socle_snapshots/tickets/S1_T03_generateur_snapshots_taxonomiques.md`

---
ticket_id: "S1_T03"
sprint: "sprint_01_socle_snapshots"
epic: "Générateur de Snapshots Taxonomiques"
title: "Générateur de snapshots taxonomiques (t1 -> t2) et hooks de capture incrémentale"
status: "planned"
priority: "P0"
complexity: "L"
depends_on:
  - "S1_T01"
  - "S1_T02"
target_modules:
  - "apps/exocortex/storage/snapshot_manager.py"
  - "src/consolidators/graph_defragmenter.py"
  - "src/consolidators/taxonomy_consolidator.py"
vram_budget: "0 Mo VRAM"
---

# S1_T03 — Générateur de snapshots taxonomiques ($t_1 \to t_2$)

## 1. Objectif
Matérialiser périodiquement le « soi à l'instant $t$ » en figeant l'état géométrique et taxonomique de la base (`macro_topic` niveau 1 et `sub_topic` niveau 2) dans `snapshot_runs` et `tree_snapshots`. Chaque nœud agrège son centroïde `bge-m3` normalisé, sa `polarity_map` $(\mu, \sigma^2)$ par axe actif, ses compteurs de croyances/entités et son score de cohésion interne, en pur CPU.

## 2. Contrats & Signatures

```python
class SnapshotManager:
    def __init__(
        self,
        db: DBManager,
        vector_adapter: LanceDBAdapter,
        embedder: EmbeddingBridge,
    ) -> None: ...

    def create_snapshot(
        self,
        trigger_type: Literal["weekly", "consolidation", "manual"] = "manual",
        snapshot_id: Optional[str] = None,
        now: Optional[datetime] = None,
        notes: str = "",
    ) -> SnapshotSummary: ...

    def list_snapshots(self, limit: int = 52) -> List[SnapshotRunRecord]: ...

    def get_snapshot_tree(
        self,
        snapshot_id: str,
        exclude_topics: Optional[Sequence[str]] = None,
    ) -> Dict[str, TreeNodeSnapshot]: ...

    def select_reference_snapshot(
        self,
        current_snapshot_id: str,
        lookback_days: int = 30,
    ) -> Optional[str]: ...
```

### Hooks de déclenchement (non bloquants)
- **Hebdomadaire :** appelé en fin de cycle de `graph_defragmenter.py` (`trigger_type="weekly"`), après hygiène des doublons.
- **Événementiel :** appelé à l'issue d'une consolidation taxonomique majeure (`taxonomy_consolidator.py`, `trigger_type="consolidation"`).
- **Manuel :** invocable par CLI / futur endpoint FastAPI (`trigger_type="manual"`).

## 3. Invariants Stricts
- **`0 Mo VRAM` :** réutilise en priorité les vecteurs `bge-m3` déjà stockés dans LanceDB ; tout embedding manquant passe uniquement par `EmbeddingBridge` CPU.
- **Horloge injectable (`now`) :** aucun appel direct non injectable à `datetime.now()` pour éviter toute bombe temporelle dans les tests.
- **Confidentialité :** la lecture filtrée (`exclude_topics`) permet d'exclure à la source les macro-catégories privées (`DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS`) pour les consommateurs externes.
- **Herméticité tests :** tests exécutés exclusivement dans `tmp_path` avec fixture `exo_env` ; `Vault_Data/` réel strictement intact.
- **Budget performance :** génération complète d'une base type (500 fiches + 34 sous-domaines + 16 macro-topics) en **`< 2,0 s` sur CPU**, poids SQLite **`< 500 Ko`** par snapshot.

## 4. Critères d'Acceptation
- [ ] `create_snapshot` calcule correctement les centroïdes normalisés L2 par `macro_topic` (niveau 1) et `macro_topic/sub_topic` (niveau 2), ainsi que `cohesion_score` (cosinus moyen des membres vs centroïde).
- [ ] Une branche sans vecteurs ou vide est gérée proprement sans division par zéro ni exception bloquante.
- [ ] `select_reference_snapshot` sélectionne le snapshot le plus proche de `J - lookback_days` (ex. $J-30$ ou $J-90$) et renvoie `None` s'il n'existe qu'un seul snapshot.
- [ ] Deux créations consécutives sur données inchangées produisent des centroïdes identiques (écart cosinus `< 1e-6`).
- [ ] Benchmark unitaire vérifiant latence `< 2 s` et taille `< 500 Ko` sur un jeu synthétique de 500 documents / 50 branches.

## 5. Critères de Sortie pour l'Audit
- Remplir les mesures de latence, empreinte disque et stabilité déterministe dans `sprint_01_socle_snapshots/audit/RESULTS_TEMPLATE.md`.
- Préparer la sérialisation d'une paire de snapshots synthétiques $(t_1, t_2)$ réutilisable par la **Sonde 3** au Sprint 3.


---

<!-- FILE 07/28: roadmap/etape_2/sprint_01_socle_snapshots/audit/AUDIT_PLAN.md -->

> **Fichier `07/28` :** `roadmap/etape_2/sprint_01_socle_snapshots/audit/AUDIT_PLAN.md`

# Plan d'Audit — Sprint 1 (`sprint_01_socle_snapshots`)

**Gate de sortie :** passage vers `sprint_02_compression_recursive_k3`  
**Référence protocole :** [01_PROTOCOLE_AUDIT_CALIBRATION.md](../../01_PROTOCOLE_AUDIT_CALIBRATION.md)

## 1. Périmètre Audité
- `S1_T01` : Contrats Pydantic v2 (`packages/schemas`), `EmbeddingBridge` CPU (`0 Mo VRAM`), `scripts/check_boundaries.py`.
- `S1_T02` : Migration SQLite `v14 → v15` (`snapshot_runs`, `tree_snapshots`, `cognitive_axes`, `seams_log`, `knowledge_edges`).
- `S1_T03` : `SnapshotManager` ($t_1 \to t_2$), compression vectorielle, hooks `graph_defragmenter.py` / `taxonomy_consolidator.py`.

## 2. Vérifications Automatisées (`0 Mo VRAM`)
1. **Non-régression globale :** exécution de `python -m pytest tests` (vérifier 0 régression et 0 modification de `Vault_Data/`).
2. **Frontières Monorepo :** `python scripts/check_boundaries.py` → `0` violation.
3. **Migration & Intégrité :** rejeu `v13 → v15` et `v14 → v15` sur copies temporaires + vérification d'idempotence.
4. **Benchmark Snapshot CPU :** génération de 5 snapshots consécutifs (graines CRN `[101..105]`) sur corpus synthétique (500 documents, 16 macro-topics, 34 sub-topics).
5. **Contrôle VRAM :** vérification qu'aucun appel Ollama/GPU n'est effectué (`OLLAMA_BASE_URL=http://127.0.0.1:9`).

## 3. Critères Go / No-Go

| Critère | Seuil Gate PASS | Bloquant ? |
| :--- | :--- | :---: |
| Allocation VRAM | `0 Mo` (`VRAM_ALLOCATION_DETECTED = 0`) | Oui |
| Modification `Vault_Data/` réel | `0` fichier modifié (`VAULT_MUTATION_DETECTED = 0`) | Oui |
| Violations frontières Monorepo | `0` | Oui |
| Migration `v14 → v15` sans perte | `100%` lignes préservées, idempotence OK | Oui |
| Latence `create_snapshot` (500 docs) | `< 2,0 s` (p95 CPU) | Oui |
| Taille stockage d'un snapshot | `< 500 Ko` dans SQLite | Oui |
| Reproductibilité CRN des centroïdes | Écart cosinus `< 1e-6` | Oui |
| Export `LATEST_HANDOFF.md` Sprint 1 | Présent et `<= 150 Ko` | Oui |


---

<!-- FILE 08/28: roadmap/etape_2/sprint_01_socle_snapshots/audit/RESULTS_TEMPLATE.md -->

> **Fichier `08/28` :** `roadmap/etape_2/sprint_01_socle_snapshots/audit/RESULTS_TEMPLATE.md`

# Rapport de Résultats d'Audit — Sprint 1 (`sprint_01_socle_snapshots`)

- **Date d'exécution :** `YYYY-MM-DD`
- **Commit audité :** `<sha>`
- **Dataset SHA-256 :** `<hash>`
- **Graines CRN :** `[101, 202, 303, 404, 505]`
- **Décision Gate Sprint 1 → Sprint 2 :** `[ ] GO` / `[ ] NO-GO`

## 1. Métriques Techniques & Contrôles d'Invariants

| Vérification | Cible | Mesuré | Statut |
| :--- | :--- | :--- | :---: |
| Empreinte VRAM (`0 Mo VRAM`) | `0 Mo` | `—` | `[ ] PASS` |
| Intégrité `Vault_Data/` réel (avant/après) | Identique | `—` | `[ ] PASS` |
| `scripts/check_boundaries.py` | `0` violation | `—` | `[ ] PASS` |
| Migration SQLite `v13/v14 → v15` | `100%` idempotent | `—` | `[ ] PASS` |
| Latence `create_snapshot` (p50 / p95 CPU) | `< 2,0 s` | `—` | `[ ] PASS` |
| Poids SQLite par snapshot (50 nœuds) | `< 500 Ko` | `—` | `[ ] PASS` |
| Reproductibilité CRN centroïdes | `< 1e-6` | `—` | `[ ] PASS` |
| Taille `LATEST_HANDOFF.md` | `<= 150 Ko` | `—` | `[ ] PASS` |

## 2. Drapeaux de Triage Mécanique
- `VRAM_ALLOCATION_DETECTED` : `0`
- `VAULT_MUTATION_DETECTED` : `0`
- `PRIVACY_TOPIC_LEAK` : `0`

## 3. État des Tickets
- [ ] `S1_T01` — Socle CPU & contrats partagés
- [ ] `S1_T02` — Migration SQLite v15
- [ ] `S1_T03` — Générateur de snapshots taxonomiques

## 4. Observations & Actions Correctives (si NO-GO)
*À compléter lors de l'exécution de l'audit.*


---

<!-- FILE 09/28: roadmap/etape_2/sprint_02_compression_recursive_k3/README.md -->

> **Fichier `09/28` :** `roadmap/etape_2/sprint_02_compression_recursive_k3/README.md`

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


---

<!-- FILE 10/28: roadmap/etape_2/sprint_02_compression_recursive_k3/tickets/S2_T01_projection_bipolaire_hierarchique.md -->

> **Fichier `10/28` :** `roadmap/etape_2/sprint_02_compression_recursive_k3/tickets/S2_T01_projection_bipolaire_hierarchique.md`

---
ticket_id: "S2_T01"
sprint: "sprint_02_compression_recursive_k3"
epic: "Projection Bipolaire Hiérarchique"
title: "Projection bipolaire hiérarchique (bge-m3 CPU) et validation de polarité croisée"
status: "planned"
priority: "P0"
complexity: "M"
depends_on:
  - "S1_T01"
  - "S1_T02"
target_modules:
  - "packages/cognitive_core/bipolar_projection.py"
  - "apps/exocortex/compiler/stage1_projection.py"
vram_budget: "0 Mo VRAM"
---

# S2_T01 — Projection bipolaire hiérarchique (`bge-m3` CPU)

## 1. Objectif
Implémenter l'Étage 1 du Compilateur de Contexte Topologique : projeter tout vecteur d'entrée $x$ (requête, note ou croyance) sur une hiérarchie d'axes bipolaires définis par leurs paires d'ancres $(e_k^+, e_k^-)$ afin d'annuler le fond lexical commun et de restaurer une polarité signée fiable :
$$s_k^{\text{brut}} = \text{clip}\Big(\kappa \cdot \big(\cos(x, e_k^+) - \cos(x, e_k^-)\big),\ -1,\ +1\Big)$$

## 2. Contrats & Signatures

```python
class BipolarProjector:
    def __init__(
        self,
        axes: Sequence[BipolarAxisSpec],
        embedder: EmbeddingBridge,
        kappa: float = 3.0,
    ) -> None: ...

    def project_vector(
        self,
        x: np.ndarray,
        domain_mask: Optional[Set[str]] = None,
    ) -> Dict[str, float]: ...

    def project_batch(
        self,
        X: np.ndarray,
        domain_mask: Optional[Set[str]] = None,
    ) -> np.ndarray: ...  # shape (N, num_axes), valeurs dans [-1, +1]

    def project_hierarchy(
        self,
        x: np.ndarray,
        domain_mask: Optional[Set[str]] = None,
    ) -> Dict[str, HierarchicalAxisScore]: ...

def assert_axis_cross_polarity(
    projector: BipolarProjector,
    axis_id: str,
    pro_texts: Sequence[str],
    contra_texts: Sequence[str],
    min_margin: float = 0.25,
) -> CrossPolarityReport: ...
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** projections calculées par produits matriciels `numpy` pur CPU (`X @ (E_pos - E_neg).T`) ; vecteurs d'ancres pré-calculés et mis en cache.
- **Qualité des labels :** chaque `short_label` comporte 3 à 5 mots, sans guillemets littéraux ni ponctuation parasite.
- **Confidentialité :** aucun texte sensible issu des catégories exclues (`DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS`) dans le référentiel d'ancres par défaut ni dans les jeux de tests.
- **Herméticité tests :** aucune lecture/écriture dans `Vault_Data/` réel.

## 4. Critères d'Acceptation
- [ ] Formule $s_k^{\text{brut}} = \text{clip}(\kappa \cdot (\cos(x, e_k^+) - \cos(x, e_k^-)), -1, +1)$ vérifiée à $10^{-6}$ près (vectorielle et scalaire).
- [ ] `project_batch` vectorisé projette 1 000 vecteurs sur 20 axes en `< 5 ms` CPU.
- [ ] Deux énoncés au lexique identique mais de polarités opposées obtiennent des scores de signes strictement opposés sur l'axe cible.
- [ ] `domain_mask` exclut proprement les axes hors périmètre sans altérer les scores des axes retenus.
- [ ] `assert_axis_cross_polarity` échoue explicitement sur un axe mal calibré ou inversé.

## 5. Critères de Sortie pour l'Audit
- **Sonde 1 (Polarité croisée) :** précision de signe $\ge 90\%$ et séparation moyenne $\overline{s^+} - \overline{s^-} \ge 0.60$ sur `polarity_pairs.jsonl`.
- Sensibilité OFAT de `kappa ∈ [1.0, 6.0]` enregistrée dans `sprint_02_compression_recursive_k3/audit/RESULTS_TEMPLATE.md`.


---

<!-- FILE 11/28: roadmap/etape_2/sprint_02_compression_recursive_k3/tickets/S2_T02_meta_axes_variance_depliage_k3.md -->

> **Fichier `11/28` :** `roadmap/etape_2/sprint_02_compression_recursive_k3/tickets/S2_T02_meta_axes_variance_depliage_k3.md`

---
ticket_id: "S2_T02"
sprint: "sprint_02_compression_recursive_k3"
epic: "Compression Récursive & Plafond K<=3"
title: "Méta-axes (mu, sigma²), résolution située I_eff et dépliage conditionnel sous K <= 3"
status: "planned"
priority: "P0"
complexity: "L"
depends_on:
  - "S2_T01"
target_modules:
  - "packages/cognitive_core/pipeline_stages.py"
  - "apps/exocortex/compiler/stage3_budget.py"
vram_budget: "0 Mo VRAM"
---

# S2_T02 — Méta-axes $(\mu_Z, \sigma_Z^2)$, résolution $I_{\text{eff}}$ & dépliage conditionnel sous $K \le 3$

## 1. Objectif
Garantir la gouvernance stricte de la complexité cognitive sans jamais lisser les tensions internes :
1. Replier chaque famille de sous-axes $\{Y, A, \dots\}$ dans son méta-axe parent $Z$ sous forme du couple $\Phi(Z) = (\mu_Z, \sigma_Z^2)$ où $\sigma_Z^2$ matérialise la variance interne (« couleur d'alerte »).
2. Calculer la résolution effective $I_{\text{eff}} \in [0, 1]$ à partir de la résonance Top-3 (limite de Halford) et des signaux de charge cognitive pour fixer le régime $K \in \{1, 2, 3\}$ et les budgets associés (`rag_top_k`, `graph_hops`, `thinking_budget`).
3. Appliquer le **dépliage conditionnel** : un méta-axe $Z$ n'est déplié vers ses enfants que si $\sigma_Z^2 > \tau_\sigma$ (`unfold_variance_threshold`) ou si $|\Delta\theta_Z| > \tau_\theta$, tout en conservant récursivement l'invariant $K \le 3$ à chaque niveau.

## 2. Contrats & Signatures

```python
class CognitiveLoadSignals(BaseModel):
    concurrent_projects: int = Field(default=1, ge=0)
    context_switches_per_hour: float = Field(default=0.0, ge=0.0)
    query_ambiguity: float = Field(default=0.0, ge=0.0, le=1.0)
    decision_stakes: float = Field(default=0.5, ge=0.0, le=1.0)

class RegimeAllocation(BaseModel):
    i_eff: float                     # [0, 1]
    regime_k: Literal[1, 2, 3]       # K=1 direct, K=2 croisé, K=3 arbitrage profond
    rag_top_k: int
    graph_hops: Literal[0, 1, 2]
    thinking_budget: int             # 0 en régime K=1

def aggregate_meta_axes(
    child_scores: Dict[str, float],
    hierarchy: Dict[str, List[str]],
    weights: Optional[Dict[str, float]] = None,
) -> Dict[str, Tuple[float, float]]: ...  # axis_id -> (mu_Z, sigma2_Z)

def compute_situated_resolution(
    meta_scores: Dict[str, Tuple[float, float]],
    load: CognitiveLoadSignals,
    params: CompilerHyperparams,
) -> RegimeAllocation: ...

def select_and_unfold_axes(
    meta_states: Sequence[AxisProjectionState],
    child_states_by_parent: Dict[str, Sequence[AxisProjectionState]],
    regime_k: Literal[1, 2, 3],
    params: CompilerHyperparams,
) -> List[AxisProjectionState]: ...
```

## 3. Invariants Stricts
- **Budget strict $K \le 3$ :** `len(result) <= regime_k <= 3` au niveau racine ET `len(axis.children) <= 3` pour tout méta-axe déplié (zéro exception).
- **Non-lissage :** un méta-axe dont deux enfants valent `-0.8` et `+0.8` donne $\mu_Z \approx 0.0$ et $\sigma_Z^2 = 0.64$ → obligatoirement détecté et éligible au dépliage.
- **`0 Mo VRAM` :** 100 % CPU déterministe.
- **Herméticité tests :** aucune écriture dans `Vault_Data/`.

## 4. Critères d'Acceptation
- [ ] Un méta-axe neutre homogène (`0.0, 0.0`) reste replié ($\sigma_Z^2 = 0$), tandis qu'un méta-axe en tension symétrique (`-0.8, +0.8`) se déplie automatiquement dès que $\sigma_Z^2 > \tau_\sigma$.
- [ ] $I_{\text{eff}}$ varie de façon monotone et prévisible entre les 3 régimes : $K=1$ produit toujours `thinking_budget == 0` et `graph_hops == 0` ; $K=3$ active `graph_hops == 2`.
- [ ] Même avec 20 méta-axes et 80 sous-axes en entrée, la sortie n'expose jamais plus de 3 axes par niveau.
- [ ] Le dépliage réduit effectivement l'entropie/variance résiduelle exposée sur les axes actifs.

## 5. Critères de Sortie pour l'Audit
- **Sonde 2 :** `0` violation de `K_BUDGET_EXCEEDED` sur 100 % du corpus, et réduction de variance interne $\ge 25\%$ sur les méta-axes dépliés.
- Sensibilité OFAT sur `unfold_variance_threshold ∈ [0.10, 0.45]` documentée dans `audit/RESULTS_TEMPLATE.md`.


---

<!-- FILE 12/28: roadmap/etape_2/sprint_02_compression_recursive_k3/tickets/S2_T03_satiete_sous_espace_actif.md -->

> **Fichier `12/28` :** `roadmap/etape_2/sprint_02_compression_recursive_k3/tickets/S2_T03_satiete_sous_espace_actif.md`

---
ticket_id: "S2_T03"
sprint: "sprint_02_compression_recursive_k3"
epic: "Satiété & Sous-Espace Actif S(T)"
title: "Mécanique de satiété, pondération contextuelle des croyances et sous-espace actif S(T)"
status: "planned"
priority: "P0"
complexity: "M"
depends_on:
  - "S2_T01"
  - "S2_T02"
target_modules:
  - "packages/cognitive_core/pipeline_stages.py"
  - "apps/exocortex/compiler/stage2_weighting.py"
vram_budget: "0 Mo VRAM"
---

# S2_T03 — Mécanique de satiété, pondération contextuelle & sous-espace actif $S(T)$

## 1. Objectif
Éviter la répétition monotone des mêmes axes ou des mêmes notes au fil d'une session tout en ancrant la sélection dans la pertinence temporelle :
1. Pondérer dynamiquement chaque croyance $b_i$ à l'instant $T$ selon :
   $$w_i(T) = \alpha \cdot \cos(\vec{v}_{b_i}, \vec{v}_{S(T)}) + \beta \cdot e^{-\lambda(T - t_i)} + \gamma \cdot \text{freq}(b_i)$$
2. Maintenir un état de **satiété** (`satiety_impulse`, `satiety_decay`) par axe et par nœud de mémoire de sorte qu'après plusieurs tours consécutifs monopolisés par un même axe, les angles adjacents non encore explorés émergent naturellement dans $S(T)$.

## 2. Contrats & Signatures

```python
class SatietyState(BaseModel):
    axis_satiety: Dict[str, float] = Field(default_factory=dict)  # [0, 1]
    node_satiety: Dict[str, float] = Field(default_factory=dict)  # [0, 1]
    turn_index: int = 0

def weight_beliefs_contextual(
    query_vec: np.ndarray,
    belief_vecs: np.ndarray,
    ages_days: np.ndarray,
    frequencies: np.ndarray,
    params: CompilerHyperparams,
    noise_floor: float = 0.05,
) -> np.ndarray: ...

def update_satiety_state(
    state: SatietyState,
    activated_axis_ids: Sequence[str],
    activated_node_ids: Sequence[str],
    params: CompilerHyperparams,
) -> SatietyState: ...

def select_active_subspace(
    raw_salience: Dict[str, float],
    satiety: SatietyState,
    regime_k: Literal[1, 2, 3],
    working_memory_lambda: float = 0.5,
) -> List[str]: ...
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** calculs purement vectoriels CPU (`numpy`), état `SatietyState` sérialisable JSON dans SQLite sans appel LLM.
- **Stabilité numérique :** la satiété reste strictement bornée dans `[0.0, 1.0]` ; `ages_days >= 0` ; les croyances sous `noise_floor` sont écartées proprement.
- **Confidentialité :** les croyances appartenant à une catégorie exclue sont filtrées avant pondération lorsqu'un profil d'exclusion (`DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS`) est actif.
- **Herméticité tests :** aucune écriture dans `Vault_Data/` ; horloge injectable pour le calcul de $(T - t_i)$.

## 4. Critères d'Acceptation
- [ ] Une croyance ancienne mais fréquemment réactivée ($\text{freq}(b_i)$ élevé) conserve un poids plancher significatif malgré $e^{-\lambda(T - t_i)}$.
- [ ] Sur une simulation déterministe de 10 tours identiques, un axe saturé perd en priorité effective après `2–3` tours et fait émerger un axe adjacent dans $S(T)$ sans jamais dépasser $K \le 3$.
- [ ] Après `N` tours sans mobilisation, la satiété d'un axe décroît exponentiellement selon `satiety_decay` vers `0.0`.
- [ ] Le sous-espace $S(T)$ retourné est strictement déterministe (ordre de départage stable en cas d'égalité de score).

## 5. Critères de Sortie pour l'Audit
- Contribution validée à la **Sonde 2** (rotation d'angles et couverture d'angles morts sous satiété).
- Balayage OFAT sur `satiety_impulse ∈ [0.10, 0.60]` et `satiety_decay ∈ [0.50, 0.95]` documenté dans `audit/RESULTS_TEMPLATE.md`.


---

<!-- FILE 13/28: roadmap/etape_2/sprint_02_compression_recursive_k3/tickets/S2_T04_integrale_duale_dissonance_coutures.md -->

> **Fichier `13/28` :** `roadmap/etape_2/sprint_02_compression_recursive_k3/tickets/S2_T04_integrale_duale_dissonance_coutures.md`

---
ticket_id: "S2_T04"
sprint: "sprint_02_compression_recursive_k3"
epic: "Intégrale Duale, Dissonance & Coutures"
title: "Intégrale duale J_total, dissonance à chaud et portes de décision / zones de couture"
status: "planned"
priority: "P0"
complexity: "M"
depends_on:
  - "S2_T02"
  - "S2_T03"
target_modules:
  - "packages/cognitive_core/pipeline_stages.py"
  - "apps/exocortex/compiler/stage4_seams.py"
vram_budget: "0 Mo VRAM"
---

# S2_T04 — Intégrale duale, dissonance à chaud & portes de décision / coutures

## 1. Objectif
Implémenter les Étages 4 et 5 du Compilateur de Contexte Topologique :
1. Confronter la tendance historique consolidée ($J_{\text{global}}$, filtrée par domaine) à la lecture focalisée du tour courant ($J_{\text{active}}$) :
   $$J_{\text{total}} = (1 - \lambda_{\text{eff}}) \cdot J_{\text{global}} + \lambda_{\text{eff}} \cdot J_{\text{active}}$$
2. Lever un drapeau explicite **`hot_dissonance`** lorsqu'une opposition de signe franche entre $J_{\text{global}}$ et $J_{\text{active}}$ franchit `hot_dissonance_delta` face à une croyance fortement ancrée.
3. Évaluer la **porte de décision** contre le seuil effectif $\theta_{\text{eff}}$ (intégrant le coût d'enjeu) et qualifier les **zones de couture** ($|\Delta\theta| = |J_{\text{total}} - \theta_{\text{eff}}| \le \tau_{\text{seam}}$) ainsi que les **angles morts** (axe fort historiquement mais absent du contexte courant).

## 2. Contrats & Signatures

```python
class DualIntegralResult(BaseModel):
    axis_id: str
    j_global: float
    j_active: float
    j_total: float
    lambda_eff: float
    hot_dissonance: bool
    dissonance_magnitude: float
    theta_eff: float
    delta_theta: float
    is_seam: bool
    seam_qualification: Literal["stable", "dialectic_tension", "hot_dissonance", "blind_spot"]
    triggering_belief_ids: List[str] = Field(default_factory=list)

def evaluate_dual_integral_and_gate(
    axis_id: str,
    j_global: float,
    j_active: float,
    internal_variance: float,
    belief_anchor_strength: float,
    decision_stakes: float,
    params: CompilerHyperparams,
    lambda_eff: float = 0.5,
    base_theta: float = 0.0,
) -> DualIntegralResult: ...
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** évaluation algébrique pure sur CPU (`< 1 ms` pour 3 axes + enfants).
- **Non-lissage des contradictions :** une opposition franche (`j_global = +0.75`, `j_active = -0.65`) ne doit jamais sortir comme `stable` même si `j_total ≈ 0.05` : elle lève `hot_dissonance = True` et expose les `triggering_belief_ids`.
- **Confidentialité :** les `triggering_belief_ids` référencés dans un export externe sont filtrés contre `DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS`.
- **Herméticité tests :** aucune interaction disque avec `Vault_Data/` réel.

## 4. Critères d'Acceptation
- [ ] Vérification exacte de $J_{\text{total}} = (1 - \lambda_{\text{eff}}) J_{\text{global}} + \lambda_{\text{eff}} J_{\text{active}}$ sur les cas limites ($\lambda_{\text{eff}} \in \{0, 0.5, 1\}$).
- [ ] Détection de `hot_dissonance = True` uniquement quand $\text{sign}(J_{\text{global}}) \neq \text{sign}(J_{\text{active}})$ et $|J_{\text{active}} - J_{\text{global}}| \ge \text{hot\_dissonance\_delta}$.
- [ ] Détection de `is_seam = True` lorsque $|\Delta\theta| \le \text{seam\_margin\_threshold}$, avec sensibilité explicite au paramètre `decision_stakes`.
- [ ] Qualification distincte et testable des 4 statuts : `stable`, `dialectic_tension`, `hot_dissonance`, `blind_spot`.
- [ ] Enregistrement optionnel dans `seams_log` (table v15) sans bloquer le chemin lecture-seule.

## 5. Critères de Sortie pour l'Audit
- Balayage OFAT sur `hot_dissonance_delta ∈ [0.20, 0.65]` et `seam_margin_threshold ∈ [0.05, 0.35]`.
- Grille 2D préliminaire `kappa × seam_margin_threshold` consignée dans `sprint_02_compression_recursive_k3/audit/RESULTS_TEMPLATE.md`.


---

<!-- FILE 14/28: roadmap/etape_2/sprint_02_compression_recursive_k3/audit/AUDIT_PLAN.md -->

> **Fichier `14/28` :** `roadmap/etape_2/sprint_02_compression_recursive_k3/audit/AUDIT_PLAN.md`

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


---

<!-- FILE 15/28: roadmap/etape_2/sprint_02_compression_recursive_k3/audit/RESULTS_TEMPLATE.md -->

> **Fichier `15/28` :** `roadmap/etape_2/sprint_02_compression_recursive_k3/audit/RESULTS_TEMPLATE.md`

# Rapport de Résultats d'Audit — Sprint 2 (`sprint_02_compression_recursive_k3`)

- **Date d'exécution :** `YYYY-MM-DD`
- **Commit audité :** `<sha>`
- **Dataset SHA-256 :** `<hash>`
- **Graines CRN :** `[101, 202, 303, 404, 505]`
- **Décision Gate Sprint 2 → Sprint 3 :** `[ ] GO` / `[ ] NO-GO`

## 1. Résultats des Sondes Actives

| Sonde | Métrique | Cible | Mesuré | Statut |
| :--- | :--- | :--- | :--- | :---: |
| **S1 — Polarité croisée** | Précision signe / Séparation moyenne | $\ge 90\%$ / $\ge 0.60$ | `—` | `[ ] PASS` |
| **S2 — Budget $K \le 3$** | Violations `K_BUDGET_EXCEEDED` | `0` | `—` | `[ ] PASS` |
| **S2 — Entropie / variance** | Réduction variance post-dépliage | $\ge 25\%$ | `—` | `[ ] PASS` |
| **Dissonance à chaud** | Rappel sur contradictions franches | $\ge 90\%$ | `—` | `[ ] PASS` |
| **Latence CPU (Étages 1–5)** | p50 / p95 | `< 35 ms` (p95) | `—` | `[ ] PASS` |

## 2. Synthèse OFAT & Grille 2D Préliminaire

| Hyperparamètre | Valeur nominale | Plage testée | Plateau stable retenu |
| :--- | :---: | :---: | :---: |
| `kappa` | `3.0` | `[1.0, 6.0]` | `—` |
| `unfold_variance_threshold` | `0.25` | `[0.10, 0.45]` | `—` |
| `seam_margin_threshold` | `0.15` | `[0.05, 0.35]` | `—` |
| `satiety_impulse` | `0.30` | `[0.10, 0.60]` | `—` |
| `satiety_decay` | `0.80` | `[0.50, 0.95]` | `—` |
| `hot_dissonance_delta` | `0.35` | `[0.20, 0.65]` | `—` |

*Couple 2D `kappa × seam_margin_threshold` retenu :* `(—, —)`

## 3. Invariants & Drapeaux de Triage
- `VRAM_ALLOCATION_DETECTED` : `0`
- `VAULT_MUTATION_DETECTED` : `0`
- `K_BUDGET_EXCEEDED` : `0`
- `PRIVACY_TOPIC_LEAK` : `0`
- Taille `LATEST_HANDOFF.md` : `— Ko` (`<= 150 Ko`)

## 4. État des Tickets
- [ ] `S2_T01` — Projection bipolaire hiérarchique
- [ ] `S2_T02` — Méta-axes, $I_{\text{eff}}$ & dépliage $K \le 3$
- [ ] `S2_T03` — Satiété & sous-espace actif $S(T)$
- [ ] `S2_T04` — Intégrale duale, dissonance & coutures

## 5. Observations & Actions Correctives (si NO-GO)
*À compléter lors de l'exécution de l'audit.*


---

<!-- FILE 16/28: roadmap/etape_2/sprint_03_moteur_differentiel_isomorphisme/README.md -->

> **Fichier `16/28` :** `roadmap/etape_2/sprint_03_moteur_differentiel_isomorphisme/README.md`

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


---

<!-- FILE 17/28: roadmap/etape_2/sprint_03_moteur_differentiel_isomorphisme/tickets/S3_T01_micro_parallaxe_session.md -->

> **Fichier `17/28` :** `roadmap/etape_2/sprint_03_moteur_differentiel_isomorphisme/tickets/S3_T01_micro_parallaxe_session.md`

---
ticket_id: "S3_T01"
sprint: "sprint_03_moteur_differentiel_isomorphisme"
epic: "Moteur Différentiel — Micro-Parallaxe"
title: "Micro-parallaxe de session (Delta P_session entre S(T) et S(T-1), pivots et angles morts)"
status: "planned"
priority: "P0"
complexity: "M"
depends_on:
  - "S2_T03"
  - "S2_T04"
target_modules:
  - "packages/cognitive_core/pipeline_stages.py"
  - "apps/exocortex/compiler/stage6_differential.py"
vram_budget: "0 Mo VRAM"
---

# S3_T01 — Micro-parallaxe de session ($\Delta P_{\text{session}}$)

## 1. Objectif
Mesurer le déplacement du sous-espace actif entre deux tours ou deux sessions consécutives ($S(T)$ vs $S(T-1)$) sur un même projet ou sujet. Détecter immédiatement les rotations d'angle, les revirements de polarité en cours de réflexion et les **angles morts** (axes situés sous le seuil représentationnel `projection_threshold` alors qu'ils sont historiquement saillants sur la branche active).

## 2. Contrats & Signatures

```python
class MicroParallaxResult(BaseModel):
    shift_magnitude: float                  # norme L2 normalisée du déplacement S(T) - S(T-1)
    pivot_detected: bool
    polarity_reversals: List[str]           # axis_ids ayant inversé leur signe
    entered_axes: List[str]                 # nouveaux axes entrés dans S(T)
    exited_axes: List[str]                  # axes sortis depuis S(T-1)
    blind_spots: List[str]                  # axes sous projection_threshold jamais mobilisés

def compute_micro_parallax(
    current_state: CompiledCognitiveFrame,
    previous_state: Optional[CompiledCognitiveFrame],
    branch_historical_axes: Dict[str, float],
    projection_threshold: float = 0.15,
    pivot_threshold: float = 0.35,
) -> MicroParallaxResult: ...
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** comparaison purement algébrique sur CPU (`< 1 ms`).
- **Premier tour sans historique (`previous_state is None`) :** retourne proprement `shift_magnitude = 0.0`, `pivot_detected = False`, tout en calculant déjà les `blind_spots` par rapport à `branch_historical_axes`.
- **Confidentialité :** aucun axe ou preuve issu de `DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS` ne figure dans `blind_spots` lorsqu'un filtre d'export est actif.
- **Herméticité tests :** zéro accès disque à `Vault_Data/` réel.

## 4. Critères d'Acceptation
- [ ] Deux tours identiques produisent `shift_magnitude == 0.0` et `pivot_detected is False`.
- [ ] Un revirement de signe sur un axe actif (ex. `+0.6 → -0.5`) est capturé dans `polarity_reversals` et lève `pivot_detected is True`.
- [ ] Un axe historiquement fort sur la branche (`>= 0.50`) mais absent ou `< projection_threshold` sur les $N$ derniers tours apparaît dans `blind_spots`.
- [ ] Journalisation optionnelle d'un événement `seam_type = 'micro_parallax'` dans `seams_log` si `pivot_detected is True`.

## 5. Critères de Sortie pour l'Audit
- Cas de non-régression (stabilité, rotation d'angle, inversion de polarité, angle mort persistant) validés et reportés dans `sprint_03_moteur_differentiel_isomorphisme/audit/RESULTS_TEMPLATE.md`.


---

<!-- FILE 18/28: roadmap/etape_2/sprint_03_moteur_differentiel_isomorphisme/tickets/S3_T02_macro_parallaxe_tree_snapshots.md -->

> **Fichier `18/28` :** `roadmap/etape_2/sprint_03_moteur_differentiel_isomorphisme/tickets/S3_T02_macro_parallaxe_tree_snapshots.md`

---
ticket_id: "S3_T02"
sprint: "sprint_03_moteur_differentiel_isomorphisme"
epic: "Moteur Différentiel — Macro-Parallaxe"
title: "Macro-parallaxe longitudinale (Delta P t1 -> t2 sur tree_snapshots)"
status: "planned"
priority: "P0"
complexity: "L"
depends_on:
  - "S1_T03"
  - "S2_T01"
target_modules:
  - "apps/exocortex/compiler/stage6_differential.py"
  - "apps/exocortex/storage/snapshot_manager.py"
vram_budget: "0 Mo VRAM"
---

# S3_T02 — Macro-parallaxe longitudinale ($\Delta P_{t_1 \to t_2}$ sur `tree_snapshots`)

## 1. Objectif
Matérialiser l'altérité intra-individuelle longitudinale en comparant deux `tree_snapshots` ($t_1$ et $t_2$, ex. snapshot courant vs $J-30$ ou $J-90$). Pour chaque branche commune (`macro_topic` ou `sub_topic`), isoler :
- le **vecteur de transformation** $\vec{\Delta}_B = \vec{c}_B(t_2) - \vec{c}_B(t_1)$ et sa norme $\|\vec{\Delta}_B\|_2$,
- les **deltas de polarité par axe** $\Delta\mu_a = \mu_a(t_2) - \mu_a(t_1)$ et l'évolution de variance $\Delta\sigma_a^2$,
- les branches apparues, disparues ou ayant subi une déformation significative.

## 2. Contrats & Signatures

```python
class BranchMacroDelta(BaseModel):
    node_path: str
    node_level: Literal[1, 2]
    snapshot_t1: str
    snapshot_t2: str
    branch_drift_norm: float                      # ||c_B(t2) - c_B(t1)||_2
    cosine_stability: float                       # cos(c_B(t1), c_B(t2))
    primary_shifted_axis: Optional[str]
    axis_polarity_deltas: Dict[str, float]        # axis_id -> delta_mu
    axis_variance_deltas: Dict[str, float]        # axis_id -> delta_var
    belief_count_delta: int
    delta_vector: Optional[List[float]] = None    # vecteur de transformation (usage interne CPU)

class MacroParallaxReport(BaseModel):
    snapshot_t1: str
    snapshot_t2: str
    drifted_branches: List[BranchMacroDelta]      # triées par branch_drift_norm décroissant
    emerged_branches: List[str]
    dormant_branches: List[str]

def compute_macro_parallax(
    snapshot_manager: SnapshotManager,
    snapshot_t1_id: str,
    snapshot_t2_id: str,
    min_drift_norm: float = 0.15,
    exclude_topics: Optional[Sequence[str]] = None,
) -> MacroParallaxReport: ...
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** lecture SQLite + algèbre vectorielle `numpy` pur CPU (`< 10 ms` pour 50 branches).
- **Confidentialité :** `exclude_topics` filtre en amont toute branche appartenant à `DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS` afin que les rapports Drive/MCP/Handoff ne mentionnent jamais ces branches.
- **Robustesse aux branches nouvelles/vides :** une branche présente uniquement en $t_2$ est classée dans `emerged_branches` (pas de crash) ; uniquement en $t_1$ dans `dormant_branches`.
- **Herméticité tests :** exécuté sur snapshots synthétiques en `tmp_path` (`Vault_Data/` intact).

## 4. Critères d'Acceptation
- [ ] Deux snapshots identiques renvoient `branch_drift_norm == 0.0`, `cosine_stability == 1.0`, `drifted_branches == []`.
- [ ] Sur `temporal_pivots.jsonl`, les branches ayant subi un pivot implanté sont identifiées avec le bon signe $\Delta\mu_a$ et classées en tête de `drifted_branches`.
- [ ] Les branches contrôles stables restent sous `min_drift_norm` (aucun faux positif dû au bruit mineur).
- [ ] Les déformations majeures peuvent être consignées dans `seams_log` (`seam_type = 'macro_delta'`).

## 5. Critères de Sortie pour l'Audit
- **Sonde 3 (Précision / rappel du delta $t_1 \to t_2$) :** Précision $\ge 85\%$, Rappel $\ge 85\%$ ($F_1 \ge 0.85$) sur `temporal_pivots.jsonl`.
- Temps d'exécution CPU consigné dans `sprint_03_moteur_differentiel_isomorphisme/audit/RESULTS_TEMPLATE.md`.


---

<!-- FILE 19/28: roadmap/etape_2/sprint_03_moteur_differentiel_isomorphisme/tickets/S3_T03_transfert_isomorphisme_inter_branches.md -->

> **Fichier `19/28` :** `roadmap/etape_2/sprint_03_moteur_differentiel_isomorphisme/tickets/S3_T03_transfert_isomorphisme_inter_branches.md`

---
ticket_id: "S3_T03"
sprint: "sprint_03_moteur_differentiel_isomorphisme"
epic: "Moteur Différentiel — Isomorphisme Inter-Branches"
title: "Transfert par isomorphisme inter-branches via LanceDB CPU (Iso(B -> B'))"
status: "planned"
priority: "P0"
complexity: "L"
depends_on:
  - "S3_T02"
target_modules:
  - "apps/exocortex/compiler/stage6_differential.py"
  - "apps/exocortex/storage/lancedb_adapter.py"
vram_budget: "0 Mo VRAM"
---

# S3_T03 — Transfert par isomorphisme inter-branches

## 1. Objectif
Détecter les basculements implicites transversaux dans le coffre : prendre le vecteur de transformation normalisé $\hat{\Delta}_B = \vec{\Delta}_B / \|\vec{\Delta}_B\|_2$ d'une branche $B$ ayant subi un pivot avéré entre $t_1$ et $t_2$, et le projeter en similarité cosinus pur CPU sur LanceDB contre les vecteurs de dérive récents (ou croyances naissantes) de toutes les autres branches $B' \neq B$ :
$$\text{Iso}(B \rightarrow B') = \cos(\hat{\Delta}_B,\; \vec{\Delta}_{B'}^{\text{récent}}) \ge \tau_{\text{iso}}$$

## 2. Contrats & Signatures

```python
class IsomorphismAlert(BaseModel):
    source_branch: str
    target_branch: str
    cosine_similarity: float
    confidence: Literal["medium", "high"]
    shared_axis_id: Optional[str] = None
    supporting_evidence_ids: List[str] = Field(default_factory=list)

class LanceDBAdapter:
    def query_by_vector(
        self,
        vector: np.ndarray,
        top_k: int = 10,
        exclude_branch: Optional[str] = None,
        exclude_topics: Optional[Sequence[str]] = None,
    ) -> List[Dict[str, Any]]: ...

def detect_cross_branch_isomorphisms(
    source_delta: BranchMacroDelta,
    candidate_branch_deltas: Dict[str, np.ndarray],
    lancedb_adapter: LanceDBAdapter,
    params: CompilerHyperparams,
    exclude_topics: Optional[Sequence[str]] = None,
    max_alerts: int = 3,
) -> List[IsomorphismAlert]: ...
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** recherche vectorielle LanceDB + produits scalaires `numpy` 100 % CPU (`< 15 ms`).
- **Auto-exclusion stricte :** une branche $B$ ne peut jamais émettre une alerte d'isomorphisme vers elle-même ni vers son propre parent/enfant taxonomique immédiat.
- **Anti-faux positifs lexicaux :** le calcul projette des **vecteurs de transformation différentiels** ($\hat{\Delta}_B$ contre $\vec{\Delta}_{B'}^{\text{récent}}$), jamais deux centroïdes statiques bruts, afin de ne pas confondre proximité de thème et vrai transfert structurel.
- **Confidentialité :** filtrage `exclude_topics` appliqué sur `source_branch`, `target_branch` et `supporting_evidence_ids`.
- **Herméticité tests :** LanceDB instancié uniquement dans `tmp_path` (`Vault_Data/` intact).

## 4. Critères d'Acceptation
- [ ] Rejet de tout candidat sous `isomorphism_min_sim` ($\tau_{\text{iso}}$) ou issu de la même branche/lignée.
- [ ] Détection des vrais transferts isomorphes implantés dans `temporal_pivots.jsonl` avec `supporting_evidence_ids` exacts.
- [ ] Rejet des pièges distracteurs (`false_isomorphism_traps` : même vocabulaire sans déformation parallèle).
- [ ] Qualification `high` vs `medium` cohérente avec les seuils calibrés et plafonnement à `max_alerts <= 3`.
- [ ] Enregistrement optionnel dans `seams_log` (`seam_type = 'isomorphism'`).

## 5. Critères de Sortie pour l'Audit
- **Sonde 4 (Taux de faux positifs d'isomorphisme) :** FPR **`< 15%`** et rappel sur vrais isomorphismes **`>= 70%`**.
- Balayage OFAT sur `isomorphism_min_sim ∈ [0.55, 0.90]` et grille 2D `isomorphism_min_sim × hot_dissonance_delta` documentés dans `audit/RESULTS_TEMPLATE.md`.


---

<!-- FILE 20/28: roadmap/etape_2/sprint_03_moteur_differentiel_isomorphisme/tickets/S3_T04_projecteur_transmission_gbnf.md -->

> **Fichier `20/28` :** `roadmap/etape_2/sprint_03_moteur_differentiel_isomorphisme/tickets/S3_T04_projecteur_transmission_gbnf.md`

---
ticket_id: "S3_T04"
sprint: "sprint_03_moteur_differentiel_isomorphisme"
epic: "Projecteur de Transmission & Grammaires GBNF"
title: "Projecteur de transmission (CompiledCognitiveFrame -> contexte compact) et grammaires GBNF anti-troncature"
status: "planned"
priority: "P0"
complexity: "M"
depends_on:
  - "S2_T04"
  - "S3_T01"
  - "S3_T02"
  - "S3_T03"
target_modules:
  - "packages/cognitive_core/transmission.py"
  - "apps/exocortex/compiler/stage5_payload.py"
  - "packages/llm_runtime/gbnf.py"
  - "packages/llm_runtime/prompt_guards.py"
vram_budget: "0 Mo VRAM"
---

# S3_T04 — Projecteur de transmission & grammaires GBNF anti-troncature

## 1. Objectif
Finaliser le pipeline du compilateur en traduisant le `CompiledCognitiveFrame` (Étages 1–6) en un **paquet de contexte compilé** court, structuré et sans ambiguïté, tout en fournissant la couche de verrouillage GBNF + garde-fous de budget additif pour les appels LLM en aval (`gemma-4` via `llama-server` ou `ollama_client`).

## 2. Contrats & Signatures

```python
class TransmissionRenderOptions(BaseModel):
    max_chars: int = 2400
    include_evidence_ids: bool = True
    include_isomorphisms: bool = True
    strip_literal_quotes: bool = True

class ContextTransmissionProjector:
    def build_frame(
        self,
        active_branch: str,
        regime: RegimeAllocation,
        active_axes: Sequence[AxisProjectionState],
        dual_results: Sequence[DualIntegralResult],
        micro_parallax: MicroParallaxResult,
        macro_delta: Optional[BranchMacroDelta] = None,
        isomorphisms: Sequence[IsomorphismAlert] = (),
        evidence_belief_ids: Sequence[str] = (),
        now: Optional[datetime] = None,
    ) -> CompiledCognitiveFrame: ...

    def render_header_block(
        self,
        frame: CompiledCognitiveFrame,
        options: Optional[TransmissionRenderOptions] = None,
    ) -> str: ...

def compile_pydantic_to_gbnf(schema_model: Type[BaseModel]) -> str: ...
def compute_additive_token_budget(reply_max_tokens: int, thinking_budget: int) -> int: ...
def split_thought_and_reply(raw_output: str) -> Tuple[str, str, List[str]]: ...  # (thinking, reply, triage_flags)
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** toute la projection, la génération GBNF et le parsing `<|channel>thought` tournent sur CPU sans charger aucun modèle ; aucun ordre de déchargement envoyé à un `llama-server` actif.
- **Zéro troncature en milieu de phrase :** si `max_chars` est atteint, la coupure s'effectue strictement sur une frontière de bloc/phrase complète (drapeau `TRUNCATED_SENTENCE = 0`).
- **Labels propres :** `short_label` sans guillemets littéraux (`QUOTE_LEAK = 0`) ; séparation nette entre posture analytique, axes actifs ($K \le 3$), tensions/coutures, deltas différentiels et preuves.
- **Confidentialité :** aucun contenu ni ID issu de `DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS` ne peut être rendu quand l'option de filtrage externe est active.
- **Herméticité tests :** zéro mutation de `Vault_Data/`.

## 4. Critères d'Acceptation
- [ ] `CompiledCognitiveFrame` généré valide intégralement le contrat JSON §5.1 de la Bible.
- [ ] `render_header_block` produit un en-tête compact (`<= max_chars`), déterministe, sans guillemets littéraux dans les labels et sans phrase coupée.
- [ ] `compute_additive_token_budget` garantit `max_tokens_total = reply_max_tokens + thinking_budget` (et `reply_max_tokens` exact quand `thinking_budget == 0` en régime $K=1$).
- [ ] `split_thought_and_reply` sépare proprement `thinking_text` et `reply_text` sur `<|channel>thought...<channel|>` et `<think>...</think>`, et lève le drapeau `UNCLOSED_THOUGHT` si la balise n'est pas refermée.
- [ ] `compile_pydantic_to_gbnf` génère une grammaire GBNF syntaxiquement valide pour les schémas critiques (Kanban, classification, audit de cohérence).
- [ ] Latence bout-en-bout des 7 étages CPU (`S2_T01` → `S3_T04`) **`< 50 ms`** (p95).

## 5. Critères de Sortie pour l'Audit
- `0` drapeau `TRUNCATED_SENTENCE`, `0` drapeau `QUOTE_LEAK`, `0` drapeau `UNCLOSED_THOUGHT` sur les cas nominaux.
- Latence bout-en-bout `< 50 ms` CPU prouvée dans `sprint_03_moteur_differentiel_isomorphisme/audit/RESULTS_TEMPLATE.md`.


---

<!-- FILE 21/28: roadmap/etape_2/sprint_03_moteur_differentiel_isomorphisme/audit/AUDIT_PLAN.md -->

> **Fichier `21/28` :** `roadmap/etape_2/sprint_03_moteur_differentiel_isomorphisme/audit/AUDIT_PLAN.md`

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


---

<!-- FILE 22/28: roadmap/etape_2/sprint_03_moteur_differentiel_isomorphisme/audit/RESULTS_TEMPLATE.md -->

> **Fichier `22/28` :** `roadmap/etape_2/sprint_03_moteur_differentiel_isomorphisme/audit/RESULTS_TEMPLATE.md`

# Rapport de Résultats d'Audit — Sprint 3 (`sprint_03_moteur_differentiel_isomorphisme`)

- **Date d'exécution :** `YYYY-MM-DD`
- **Commit audité :** `<sha>`
- **Dataset SHA-256 :** `<hash>`
- **Graines CRN :** `[101, 202, 303, 404, 505]`
- **Décision Gate Sprint 3 → Sprint 4 :** `[ ] GO` / `[ ] NO-GO`

## 1. Résultats des Sondes Actives

| Sonde | Métrique | Cible | Mesuré | Statut |
| :--- | :--- | :--- | :--- | :---: |
| **S1 — Polarité croisée (non-rég.)** | Précision / Séparation | $\ge 90\%$ / $\ge 0.60$ | `—` | `[ ] PASS` |
| **S2 — Plafond $K \le 3$ (non-rég.)** | Violations / Réduction var. | `0` / $\ge 25\%$ | `—` | `[ ] PASS` |
| **S3 — Delta $t_1 \to t_2$** | Précision / Rappel / $F_1$ | $\ge 85\%$ / $\ge 85\%$ / $\ge 0.85$ | `—` | `[ ] PASS` |
| **S4 — Isomorphisme** | FPR / Rappel | `< 15%` / $\ge 70\%$ | `—` | `[ ] PASS` |
| **Latence bout-en-bout (7 étages)** | p50 / p95 CPU | `< 50 ms` (p95) | `—` | `[ ] PASS` |

## 2. Calibration Différentielle (`isomorphism_min_sim`)
- Plage OFAT testée : `[0.55, 0.90]` (pas `0.05`)
- Plateau stable retenu : `—`
- Couple 2D `isomorphism_min_sim × hot_dissonance_delta` retenu : `(—, —)`

## 3. Drapeaux de Triage Mécanique
- `VRAM_ALLOCATION_DETECTED` : `0`
- `VAULT_MUTATION_DETECTED` : `0`
- `K_BUDGET_EXCEEDED` : `0`
- `PRIVACY_TOPIC_LEAK` : `0`
- `TRUNCATED_SENTENCE` : `0`
- `QUOTE_LEAK` : `0`
- `UNCLOSED_THOUGHT` (détection sur cas injectés) : `100%`
- Taille `LATEST_HANDOFF.md` : `— Ko` (`<= 150 Ko`)

## 4. État des Tickets
- [ ] `S3_T01` — Micro-parallaxe de session
- [ ] `S3_T02` — Macro-parallaxe sur `tree_snapshots`
- [ ] `S3_T03` — Transfert par isomorphisme inter-branches
- [ ] `S3_T04` — Projecteur de transmission & grammaires GBNF

## 5. Observations & Actions Correctives (si NO-GO)
*À compléter lors de l'exécution de l'audit.*


---

<!-- FILE 23/28: roadmap/etape_2/sprint_04_integration_v096_audit/README.md -->

> **Fichier `23/28` :** `roadmap/etape_2/sprint_04_integration_v096_audit/README.md`

# Sprint 4 — Intégration `cerveau-deux v0.9.6`, Command Center FastAPI & Harnais d'Audit/Calibration

*   **Dossier :** `roadmap/etape_2/sprint_04_integration_v096_audit/`
*   **Référence Bible :** [00_BIBLE_ETAPE_2.md](../00_BIBLE_ETAPE_2.md) (§2.4, §3)
*   **Protocole d'audit :** [01_PROTOCOLE_AUDIT_CALIBRATION.md](../01_PROTOCOLE_AUDIT_CALIBRATION.md)
*   **Contrainte matérielle :** `0 Mo VRAM` sur tous les chemins de compilation, API lecture, export Drive et campagnes d'audit.

## Objectif du Sprint
Brancher le Compilateur de Contexte Topologique et le Moteur Différentiel sur l'écosystème opérationnel `v0.9.6`, puis exécuter la calibration complète et produire le `LATEST_HANDOFF.md` final de l'Étape 2 :
1. Brancher **`socratic_engine.py`** (`challenge_idea` v2 sur coutures & delta $t_1 \to t_2$) et **`drive_compiler.py`** (injection du bloc court `[Dérives & Coutures Actives (Top-3)]` dans `Profil_Cognitif.md` / `00_CORE` pour supprimer l'hystérésis sans toucher aux sections manuelles).
2. Exposer les endpoints FastAPI `/api/v2/compiler/*` et intégrer les **3 vues dédiées** dans `src/web_gui/` (Radar méta-axes $K \le 3$, Timeline $\Delta P_{t_1 \to t_2}$, Ponts d'isomorphisme) en actant la dépréciation définitive de `ui_streamlit/`.
3. Livrer et exécuter le **harnais d'audit et de calibration complet** (`packages/audit_harness` : CRN, OFAT sur les 7 hyperparamètres, grilles 2D, 5 sondes obligatoires et export `LATEST_HANDOFF.md <= 150 Ko`).

## Tickets du Sprint (3)

| ID | Ticket | Dépendances | Statut |
| :--- | :--- | :--- | :---: |
| `S4_T01` | [Branchement `socratic_engine.py` & `drive_compiler.py` (bloc dynamique anti-hystérésis)](tickets/S4_T01_branchement_socratic_engine_drive_compiler.md) | `S3_T02`, `S3_T03`, `S3_T04` | `planned` |
| `S4_T02` | [Endpoints FastAPI (`/api/v2/compiler/*`) & vues des coutures dans `src/web_gui/`](tickets/S4_T02_endpoints_fastapi_vue_coutures_web_gui.md) | `S3_T04`, `S4_T01` | `planned` |
| `S4_T03` | [Harnais d'audit & calibration (CRN, OFAT, grille 2D, 5 sondes, `LATEST_HANDOFF.md <= 150 Ko`)](tickets/S4_T03_harnais_audit_calibration_handoff.md) | `S4_T01`, `S4_T02` | `planned` |

## Porte d'Audit Finale Étape 2 (Sprint Gate)
* Plan détaillé : [audit/AUDIT_PLAN.md](audit/AUDIT_PLAN.md)
* Gabarit de résultats : [audit/RESULTS_TEMPLATE.md](audit/RESULTS_TEMPLATE.md)
* Critères Go/No-Go clés : **5/5 sondes obligatoires PASS** (incluant Sonde 5 anti-hystérésis), OFAT 7 hyperparamètres + grilles 2D complets, `0` fuite de confidentialité (`DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS`), `LATEST_HANDOFF.md <= 150 Ko`, `0 Mo VRAM`, 100 % des tests de contrat API ↔ `app.js` verts.


---

<!-- FILE 24/28: roadmap/etape_2/sprint_04_integration_v096_audit/tickets/S4_T01_branchement_socratic_engine_drive_compiler.md -->

> **Fichier `24/28` :** `roadmap/etape_2/sprint_04_integration_v096_audit/tickets/S4_T01_branchement_socratic_engine_drive_compiler.md`

---
ticket_id: "S4_T01"
sprint: "sprint_04_integration_v096_audit"
epic: "Intégration Socrate & Drive Anti-Hystérésis"
title: "Branchement socratic_engine.py (challenge_idea v2) et drive_compiler.py (bloc dynamique anti-hystérésis)"
status: "planned"
priority: "P0"
complexity: "L"
depends_on:
  - "S3_T02"
  - "S3_T03"
  - "S3_T04"
target_modules:
  - "src/consolidators/socratic_engine.py"
  - "src/consolidators/drive_compiler.py"
  - "src/mcp/exocortex_mcp_server.py"
vram_budget: "0 Mo VRAM (compilation) ; LLM aval uniquement sur invocation explicite"
---

# S4_T01 — Branchement `socratic_engine.py` & `drive_compiler.py`

## 1. Objectif
Connecter les sorties du Compilateur de Contexte Topologique et du Moteur Différentiel aux deux consommateurs clés de `cerveau-deux v0.9.6` :
1. **`socratic_engine.py` (`challenge_idea` v2) :** remplacer le retrieval plat par la consommation directe du `CompiledCognitiveFrame` (axes $K \le 3$, couture $|\Delta\theta|$, croyance historique `belief_id` à $t_1$ vs position à $t_2$, alertes d'isomorphisme) pour formuler des contre-arguments chirurgicaux.
2. **`drive_compiler.py` (anti-hystérésis) :** annexer dans `Profil_Cognitif.md` (et l'export `00_CORE_IDENTITE_ET_STYLE.md`) un bloc balisé dynamique **`## [Dérives & Coutures Actives (Top-3)]`** reflétant le dernier delta $t_1 \to t_2$ sans jamais écraser les sections manuelles de l'utilisateur.

## 2. Contrats & Signatures

```python
# src/consolidators/socratic_engine.py
def build_socratic_differential_context(
    idea_text: str,
    compiler: ExocortexContextCompiler,
    snapshot_manager: SnapshotManager,
    exclude_topics: Optional[Sequence[str]] = None,
) -> Tuple[CompiledCognitiveFrame, str]: ...  # (frame, en-tête compilé pur CPU)

# src/consolidators/drive_compiler.py
DYNAMIC_SEAMS_START = "<!-- exo:section:derives_coutures:start -->"
DYNAMIC_SEAMS_END = "<!-- exo:section:derives_coutures:end -->"

def render_active_seams_block(
    macro_report: MacroParallaxReport,
    isomorphisms: Sequence[IsomorphismAlert],
    top_axes: Sequence[AxisProjectionState],
    exclude_topics: Sequence[str],
    max_items: int = 3,
) -> str: ...

def update_cognitive_profile_seams_section(
    profile_path: Path,
    seams_block: str,
) -> bool: ...  # écriture atomique, préserve 100% du contenu hors balises
```

## 3. Invariants Stricts
- **`0 Mo VRAM` en compilation et export Drive :** `build_socratic_differential_context` et `render_active_seams_block` n'appellent jamais le LLM ni le GPU ; seul le rendu dialectique final de `challenge_idea` (optionnel en mode CPU) peut invoquer le LLM en aval sous `vram.lock`.
- **Confidentialité absolue :**
  - `drive_compiler.py` applique strictement `DRIVE_EXCLUDED_TOPICS` sur toutes les branches, croyances et isomorphismes du bloc `[Dérives & Coutures Actives (Top-3)]`.
  - `exocortex_mcp_server.py` (`challenge_idea` / `start_socratic_session`) applique strictement `MCP_EXCLUDED_TOPICS`.
- **Préservation des notes manuelles (invariant `I2`) :** toute ligne écrite manuellement dans `Profil_Cognitif.md` hors des balises `exo:section:derives_coutures` est préservée à l'octet près ; écriture atomique via `atomic_io`.
- **Herméticité tests :** tests exécutés exclusivement sur `tmp_path` (`Vault_Data/` réel strictement intact).

## 4. Critères d'Acceptation
- [ ] `challenge_idea` v2 cite explicitement l'axe en tension, la valeur $|\Delta\theta|$, le `belief_id` historique à $t_1$ et les éventuels isomorphismes détectés.
- [ ] En cas d'absence de `tree_snapshots` (premier démarrage), repli propre sur la micro-parallaxe + `CompiledCognitiveFrame` sans erreur.
- [ ] `update_cognitive_profile_seams_section` insère ou met à jour le bloc Top-3 de façon idempotente (2 passages = contenu identique) sans jamais altérer les sections manuelles.
- [ ] Un pivot sur une catégorie de `DRIVE_EXCLUDED_TOPICS` (ex. `Sante_et_Pharmacologie`) n'apparaît jamais dans le bloc exporté vers `00_CORE` ni dans les réponses MCP.
- [ ] Non-régression complète des suites `test_v083_dialectic_engine_verification.py`, `test_v091_socratic_launcher_kanban_verification.py` et `test_v094_privacy_verification.py`.

## 5. Critères de Sortie pour l'Audit
- **Sonde 5 (Effet anti-hystérésis sur `Profil_Cognitif.md`) :** `100%` détection du pivot récent dans le bloc dynamique, `0` altération des sections manuelles, `0` fuite `DRIVE_EXCLUDED_TOPICS` (`PRIVACY_TOPIC_LEAK = 0`).


---

<!-- FILE 25/28: roadmap/etape_2/sprint_04_integration_v096_audit/tickets/S4_T02_endpoints_fastapi_vue_coutures_web_gui.md -->

> **Fichier `25/28` :** `roadmap/etape_2/sprint_04_integration_v096_audit/tickets/S4_T02_endpoints_fastapi_vue_coutures_web_gui.md`

---
ticket_id: "S4_T02"
sprint: "sprint_04_integration_v096_audit"
epic: "Command Center FastAPI & Vues Coutures"
title: "Endpoints FastAPI (/api/v2/compiler/*) et vues Coutures / Delta / Isomorphisme dans src/web_gui/"
status: "planned"
priority: "P1"
complexity: "L"
depends_on:
  - "S3_T04"
  - "S4_T01"
target_modules:
  - "src/api/server.py"
  - "src/api/compiler_routes.py"
  - "src/web_gui/index.html"
  - "src/web_gui/app.js"
  - "src/web_gui/styles.css"
vram_budget: "0 Mo VRAM"
---

# S4_T02 — Endpoints FastAPI & vue des coutures dans `src/web_gui/`

## 1. Objectif
Exposer les capacités du Compilateur de Contexte Topologique et du Moteur Différentiel dans le **Command Center Web FastAPI** (`src/api/` + `src/web_gui/`), interface principale unique (remplacement définitif de `ui_streamlit/`), à travers des endpoints versionnés `/api/v2/compiler/*` et 3 sous-vues interactives :
1. **Radar des Méta-Axes ($K \le 3$) :** polarité $\mu_Z$, code couleur piloté par la variance interne $\sigma_Z^2$, et dépliage interactif vers les sous-axes enfants.
2. **Timeline d'Actualisation ($\Delta P_{t_1 \to t_2}$) :** sélecteur de deux `tree_snapshots` affichant le classement des branches par norme de déformation $\|\vec{\Delta}_B\|_2$.
3. **Ponts d'Isomorphisme & Coutures Ouvertes :** liste des alertes $\text{Iso}(B \to B')$ et des coutures (`seams_log`) avec action de reconnaissance (`acknowledged` / `resolved`).

## 2. Contrats & Signatures

### Endpoints FastAPI (`APIRouter(prefix="/api/v2/compiler")`)
```text
GET  /api/v2/compiler/frame?branch=<path>&query=<q>   -> CompiledCognitiveFrame (0 Mo VRAM, lecture seule)
GET  /api/v2/compiler/snapshots                        -> List[SnapshotRunRecord]
POST /api/v2/compiler/snapshots                        -> SnapshotSummary (protégé par jeton local_auth)
GET  /api/v2/compiler/delta?t1=<id>&t2=<id>            -> MacroParallaxReport
GET  /api/v2/compiler/isomorphisms?t1=<id>&t2=<id>     -> List[IsomorphismAlert]
GET  /api/v2/compiler/seams?status=open                -> List[SeamEventRecord]
PATCH /api/v2/compiler/seams/{seam_id}                 -> SeamEventRecord (statut validé Enum + local_auth)
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** aucun endpoint `/api/v2/compiler/*` n'invoque Ollama, `llama-server` ni ne prend `vram.lock`.
- **Sécurité locale (`v0.5.2` / `v0.9.4`) :**
  - Écoute exclusive sur `127.0.0.1`, contrôle `Host`, rejet `Sec-Fetch-Site: cross-site` (`403`), CORS restreint.
  - Toutes les routes d'écriture (`POST /snapshots`, `PATCH /seams/{id}`) exigent le jeton `local_auth` (`TOKEN_HEADER`).
  - **Zéro XSS :** tout texte affiché dans `src/web_gui/app.js` est échappé (`textContent` / fonction d'échappement existante) sous la Content-Security-Policy existante (aucun script inline ni CDN non épinglé).
- **Confidentialité :** aucun chemin système interne ni contenu privé non sollicité exposé sur une origine tierce.
- **Herméticité tests :** tests via `TestClient(app)` sur base temporaire (`exo_env`), `Vault_Data/` intact.

## 4. Critères d'Acceptation
- [ ] Tous les endpoints `/api/v2/compiler/*` répondent avec des schémas Pydantic stricts et valident les statuts (`422` sur statut de couture inconnu).
- [ ] `POST /snapshots` et `PATCH /seams/{id}` renvoient `401`/`403` sans jeton local ou sur requête inter-site (`Sec-Fetch-Site: cross-site`).
- [ ] Les 3 sous-vues dans `src/web_gui/` (Radar $K \le 3$, Timeline $\Delta P_{t_1 \to t_2}$, Ponts d'isomorphisme) sont câblées sur l'API réelle avec gestion propre de l'état vide (« aucun snapshot encore créé »).
- [ ] Tests de contrat API ↔ `app.js` ajoutés (motif `test_v054`) vérifiant que chaque route appelée dans `app.js` existe dans FastAPI et que chaque clé JSON lue correspond au schéma Pydantic.
- [ ] Dépréciation de `src/dashboard/app.py` (Streamlit) documentée (aucune nouvelle vue ajoutée dans Streamlit).

## 5. Critères de Sortie pour l'Audit
- 100 % des tests de contrat API ↔ `app.js` et des tests de sécurité (`403` cross-site, `401` sans jeton, 0 interpolation `innerHTML` non échappée) passent sur CPU.
- Latence API `/api/v2/compiler/frame` `< 60 ms` (p95 CPU) reportée dans `audit/RESULTS_TEMPLATE.md`.


---

<!-- FILE 26/28: roadmap/etape_2/sprint_04_integration_v096_audit/tickets/S4_T03_harnais_audit_calibration_handoff.md -->

> **Fichier `26/28` :** `roadmap/etape_2/sprint_04_integration_v096_audit/tickets/S4_T03_harnais_audit_calibration_handoff.md`

---
ticket_id: "S4_T03"
sprint: "sprint_04_integration_v096_audit"
epic: "Harnais d'Audit, Calibration & Handoff"
title: "Harnais d'audit et calibration (CRN, OFAT, grille 2D, 5 sondes, LATEST_HANDOFF.md <= 150 Ko)"
status: "planned"
priority: "P0"
complexity: "L"
depends_on:
  - "S4_T01"
  - "S4_T02"
target_modules:
  - "packages/audit_harness/runner.py"
  - "packages/audit_harness/sweeps.py"
  - "packages/audit_harness/triage.py"
  - "packages/audit_harness/aggregator.py"
  - "packages/audit_harness/handoff.py"
  - "apps/exocortex/probes/"
vram_budget: "0 Mo VRAM"
---

# S4_T03 — Harnais d'audit, calibration & compilateur `LATEST_HANDOFF.md` (`<= 150 Ko`)

## 1. Objectif
Industrialiser la boucle d'évaluation et de calibration de l'Étape 2 conformément à [01_PROTOCOLE_AUDIT_CALIBRATION.md](../../01_PROTOCOLE_AUDIT_CALIBRATION.md) :
1. Exécuter de façon déterministe (graines fixes **CRN**) les **5 sondes obligatoires** sur le dataset figé CPU (`polarity_pairs.jsonl`, `temporal_pivots.jsonl`, `vault_sample_anon.jsonl`).
2. Automatiser le **balayage OFAT** sur les 7 hyperparamètres (`kappa`, `unfold_variance_threshold`, `seam_margin_threshold`, `satiety_impulse`, `satiety_decay`, `isomorphism_min_sim`, `hot_dissonance_delta`) et la **grille 2D** sur les couples critiques (`kappa × seam_margin_threshold`, `unfold_variance_threshold × satiety_impulse`, `isomorphism_min_sim × hot_dissonance_delta`).
3. Compiler un artefact unique **`LATEST_HANDOFF.md`** strictement plafonné à **`<= 150 Ko`** (`<= 153 600` octets) incluant métriques agrégées, plateaux de calibration, drapeaux de triage mécanique et duels qualitatifs appariés (RAG plat vs Compilateur Topologique).

## 2. Contrats & Signatures

```python
class AuditProbe(Protocol):
    probe_id: str  # "S1_polarity" | "S2_budget_k3" | "S3_macro_delta" | "S4_isomorphism_fpr" | "S5_anti_hysteresis"
    def run(self, params: CompilerHyperparams, seed: int, dataset: FrozenAuditDataset) -> ProbeResult: ...

class CRNAuditRunner:
    def run_campaign(
        self,
        probes: Sequence[AuditProbe],
        params: CompilerHyperparams,
        seeds: Sequence[int] = (101, 202, 303, 404, 505),
    ) -> CampaignReport: ...

def run_ofat_sweep(
    runner: CRNAuditRunner,
    base_params: CompilerHyperparams,
    sweep_grid: Dict[str, Sequence[float]],
) -> OFATReport: ...

def run_2d_grid_sweep(
    runner: CRNAuditRunner,
    base_params: CompilerHyperparams,
    param_x: str, values_x: Sequence[float],
    param_y: str, values_y: Sequence[float],
) -> Grid2DReport: ...

def compile_latest_handoff(
    campaign: CampaignReport,
    ofat: Optional[OFATReport],
    grid_2d: Optional[Grid2DReport],
    paired_duels: Sequence[PairedDuelCase],
    output_path: Path,
    max_bytes: int = 153_600,  # 150 Ko strict
) -> Path: ...
```

## 3. Invariants Stricts
- **`0 Mo VRAM` :** 100 % des 5 sondes, des sweeps OFAT et des grilles 2D s'exécutent sur CPU sans aucun appel LLM/GPU.
- **Plafond dur `<= 150 Ko` :** `compile_latest_handoff` garantit `output_path.stat().st_size <= 153_600` octets par compression structurée (jamais de troncature au milieu d'une phrase ou d'un tableau Markdown).
- **Confidentialité :** vérification mécanique (`PRIVACY_TOPIC_LEAK = 0`) garantissant qu'aucun topic de `DRIVE_EXCLUDED_TOPICS` / `MCP_EXCLUDED_TOPICS` n'apparaît dans le dataset figé ni dans `LATEST_HANDOFF.md`.
- **Herméticité tests :** aucune lecture/écriture sur `Vault_Data/` réel ; exécution de bout en bout reproductible à $10^{-6}$ près sur graines CRN identiques.

## 4. Critères d'Acceptation
- [ ] Les 5 sondes obligatoires (`S1` à `S5`) sont implémentées et exécutables par une commande unique CPU.
- [ ] Deux exécutions identiques avec les mêmes graines CRN produisent des scores strictement égaux (`delta <= 1e-6`).
- [ ] Le balayage OFAT couvre les 7 hyperparamètres et la grille 2D couvre `kappa × seam_margin_threshold` (plus les couples secondaires).
- [ ] Le triage mécanique vérifie tous les drapeaux (`K_BUDGET_EXCEEDED`, `VRAM_ALLOCATION_DETECTED`, `VAULT_MUTATION_DETECTED`, `PRIVACY_TOPIC_LEAK`, `UNCLOSED_THOUGHT`, `TRUNCATED_SENTENCE`, `QUOTE_LEAK`).
- [ ] Test dédié prouvant que même avec 500 traces synthétiques en entrée, `LATEST_HANDOFF.md` reste `<= 153 600` octets et syntaxiquement intègre.

## 5. Critères de Sortie pour l'Audit
- Exécution complète de la campagne finale dans `sprint_04_integration_v096_audit/audit/` produisant :
  - `RESULTS_TEMPLATE.md` complété (5/5 sondes PASS),
  - `LATEST_HANDOFF.md` (`<= 150 Ko`) validant le passage en production de l'Étape 2.


---

<!-- FILE 27/28: roadmap/etape_2/sprint_04_integration_v096_audit/audit/AUDIT_PLAN.md -->

> **Fichier `27/28` :** `roadmap/etape_2/sprint_04_integration_v096_audit/audit/AUDIT_PLAN.md`

# Plan d'Audit Final — Sprint 4 (`sprint_04_integration_v096_audit`)

**Gate de sortie :** validation finale Étape 2 & mise en production  
**Référence protocole :** [01_PROTOCOLE_AUDIT_CALIBRATION.md](../../01_PROTOCOLE_AUDIT_CALIBRATION.md)

## 1. Périmètre Audité
- `S4_T01` : Branchement `socratic_engine.py` (`challenge_idea` v2) & `drive_compiler.py` (`[Dérives & Coutures Actives (Top-3)]` dans `Profil_Cognitif.md` / `00_CORE`) + filtrage MCP.
- `S4_T02` : Endpoints FastAPI `/api/v2/compiler/*` et 3 nouvelles vues dans `src/web_gui/` (sécurité, CSP, contrat API ↔ `app.js`).
- `S4_T03` : Harnais complet `packages/audit_harness` (CRN, OFAT 7 hyperparamètres, grilles 2D, 5 sondes obligatoires, `LATEST_HANDOFF.md <= 150 Ko`).

## 2. Campagne Finale de Calibration & Non-Régression (`0 Mo VRAM`)
1. **Suite complète `python -m pytest tests`** (non-régression intégrale Étape 1 + Étape 2, instantané `Vault_Data/` identique avant/après).
2. **Vérification frontières :** `python scripts/check_boundaries.py` (`0` violation).
3. **Exécution des 5 Sondes Obligatoires (CRN `[101..105]`) :**
   - `S1` Polarité croisée
   - `S2` Stabilité $K \le 3$ & réduction d'entropie résiduelle
   - `S3` Précision / rappel du delta $t_1 \to t_2$
   - `S4` Taux de faux positifs d'isomorphisme
   - `S5` Effet anti-hystérésis sur `Profil_Cognitif.md` (préservation sections manuelles + filtrage `DRIVE_EXCLUDED_TOPICS`)
4. **Balayage OFAT complet (7 hyperparamètres)** + **Grilles 2D** (`kappa × seam_margin_threshold`, `unfold_variance_threshold × satiety_impulse`, `isomorphism_min_sim × hot_dissonance_delta`).
5. **Génération de `LATEST_HANDOFF.md`** (`<= 150 Ko`) incluant 5 duels qualitatifs appariés (RAG plat `v0.9.6` vs Compilateur Topologique Étape 2).

## 3. Critères Go / No-Go Final Étape 2

| Critère | Seuil Gate PASS | Bloquant ? |
| :--- | :--- | :---: |
| **Sonde 1** — Polarité croisée | Précision $\ge 90\%$, séparation $\ge 0.60$ | Oui |
| **Sonde 2** — Plafond $K \le 3$ & entropie | `0` violation, réduction variance $\ge 25\%$ | Oui |
| **Sonde 3** — Delta $t_1 \to t_2$ | Précision $\ge 85\%$, Rappel $\ge 85\%$ ($F_1 \ge 0.85$) | Oui |
| **Sonde 4** — Isomorphisme | FPR `< 15%`, Rappel $\ge 70\%$ | Oui |
| **Sonde 5** — Anti-hystérésis `Profil_Cognitif.md` | `100%` pivot reflété, `0` perte manuelle, `0` fuite privée | Oui |
| Sécurité API `/api/v2/compiler/*` & `app.js` | `403` cross-site, `401` sans jeton, `0` XSS | Oui |
| Latence CPU compilateur / API (p95) | `< 50 ms` compilateur / `< 60 ms` API | Oui |
| Empreinte VRAM & intégrité `Vault_Data/` | `0 Mo VRAM`, `0` mutation coffre | Oui |
| Artefact `LATEST_HANDOFF.md` | Présent, intègre, taille `<= 150 Ko` | Oui |


---

<!-- FILE 28/28: roadmap/etape_2/sprint_04_integration_v096_audit/audit/RESULTS_TEMPLATE.md -->

> **Fichier `28/28` :** `roadmap/etape_2/sprint_04_integration_v096_audit/audit/RESULTS_TEMPLATE.md`

# Rapport Final d'Audit & Calibration — Sprint 4 (`sprint_04_integration_v096_audit`)

- **Date d'exécution :** `YYYY-MM-DD`
- **Commit audité :** `<sha>`
- **Dataset SHA-256 :** `<hash>`
- **Graines CRN :** `[101, 202, 303, 404, 505]`
- **Décision Gate Finale Étape 2 :** `[ ] GO PRODUCTION` / `[ ] NO-GO`

## 1. Synthèse des 5 Sondes Obligatoires

| # | Sonde | Métrique clé | Cible | Baseline RAG plat | Compilateur Étape 2 | Statut |
| :-: | :--- | :--- | :--- | :---: | :---: | :---: |
| **S1** | Polarité croisée | Précision / Séparation | $\ge 90\%$ / $\ge 0.60$ | `—` | `—` | `[ ] PASS` |
| **S2** | Plafond $K \le 3$ & entropie | Violations / Réduction var. | `0` / $\ge 25\%$ | `—` | `—` | `[ ] PASS` |
| **S3** | Delta $t_1 \to t_2$ | Précision / Rappel / $F_1$ | $\ge 85\%$ / $\ge 85\%$ / $\ge 0.85$ | `—` | `—` | `[ ] PASS` |
| **S4** | Isomorphisme inter-branches | FPR / Rappel | `< 15%` / $\ge 70\%$ | `—` | `—` | `[ ] PASS` |
| **S5** | Anti-hystérésis `Profil_Cognitif.md` | Pivot / Intégrité / Confidentialité | `100%` / `0` perte / `0` fuite | `—` | `—` | `[ ] PASS` |

## 2. Hyperparamètres Calibrés Retenus (OFAT + Grilles 2D)

| Hyperparamètre | Nominal | Plage OFAT | Valeur calibrée retenue | Plateau de stabilité |
| :--- | :---: | :---: | :---: | :---: |
| `kappa` | `3.0` | `[1.0, 6.0]` | `—` | `—` |
| `unfold_variance_threshold` | `0.25` | `[0.10, 0.45]` | `—` | `—` |
| `seam_margin_threshold` | `0.15` | `[0.05, 0.35]` | `—` | `—` |
| `satiety_impulse` | `0.30` | `[0.10, 0.60]` | `—` | `—` |
| `satiety_decay` | `0.80` | `[0.50, 0.95]` | `—` | `—` |
| `isomorphism_min_sim` | `0.72` | `[0.55, 0.90]` | `—` | `—` |
| `hot_dissonance_delta` | `0.35` | `[0.20, 0.65]` | `—` | `—` |

*Couples 2D retenus :*
- `kappa × seam_margin_threshold` : `(—, —)`
- `unfold_variance_threshold × satiety_impulse` : `(—, —)`
- `isomorphism_min_sim × hot_dissonance_delta` : `(—, —)`

## 3. Performances, Sécurité & Drapeaux de Triage
- Latence CPU compilateur 7 étages (p50 / p95) : `— ms` / `— ms` (`< 50 ms`)
- Latence API `/api/v2/compiler/frame` (p95) : `— ms` (`< 60 ms`)
- `VRAM_ALLOCATION_DETECTED` : `0`
- `VAULT_MUTATION_DETECTED` : `0`
- `K_BUDGET_EXCEEDED` : `0`
- `PRIVACY_TOPIC_LEAK` : `0`
- `TRUNCATED_SENTENCE` / `QUOTE_LEAK` / `UNCLOSED_THOUGHT` : `0` / `0` / `0`
- Contrat API ↔ `src/web_gui/app.js` & sécurité (`403`/`401`/CSP) : `[ ] PASS`
- `LATEST_HANDOFF.md` généré : `— Ko` (`<= 150 Ko`)

## 4. État des Tickets
- [ ] `S4_T01` — Branchement `socratic_engine.py` & `drive_compiler.py`
- [ ] `S4_T02` — Endpoints FastAPI & vues dans `src/web_gui/`
- [ ] `S4_T03` — Harnais d'audit/calibration & `LATEST_HANDOFF.md`

## 5. Décision & Suites
*À compléter lors de la revue finale de l'Étape 2.*


---
