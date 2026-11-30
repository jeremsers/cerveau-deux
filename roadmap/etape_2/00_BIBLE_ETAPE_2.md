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
