# Spécification Fonctionnelle & Architecturale — Étape 2
## Compilateur Cognitif Différentiel & Moteur d'Altérité Intra-Individuelle

*   **Projet :** Exocortex / `cerveau-deux`
*   **Socle de référence :** `cerveau-deux v0.9.6` (Taxonomie fractale 3 niveaux, `beliefs`, `socratic_engine.py`, `graph_defragmenter.py`, `drive_compiler.py`, Command Center FastAPI)
*   **Statut :** Document de référence (« Bible de l'Étape 2 »)
*   **Contrainte matérielle absolue :** `0 Mo VRAM` sur le chemin critique de compilation (100 % CPU, algèbre linéaire légère sur vecteurs `bge-m3`, SQLite + LanceDB)

---

## 1. Vision, Principes Fondateurs & Rupture avec l'Étape 1

### 1.1 Du RAG statique au Diagnostic Différentiel
L'Étape 1 (`cerveau-deux v0.9.6`) a permis de construire une mémoire personnelle structurée, indexée vectoriellement et organisée selon une taxonomie fractale à trois niveaux (`macro_topic` $\rightarrow$ `sub_topic` $\rightarrow$ `entities`). Toutefois, un système basé uniquement sur la recherche sémantique classique souffre de deux biais majeurs :
1.  **L'hystérésis du profil :** un profil cognitif statique (`Profil_Cognitif.md`) lisse les évolutions récentes et renvoie une image moyenne, souvent obsolète, de la pensée de l'utilisateur.
2.  **L'aveuglement temporel :** retrouver un ancien message sur le même thème ne dit rien de la *déformation* subie par un axiome entre un instant $t_1$ et un instant $t_2$.

L'**Étape 2** introduit le **Compilateur Cognitif Différentiel**. Son objectif n'est plus seulement de *retrouver* de l'information, mais de **mesurer l'altérité intra-individuelle** : traiter le « soi à $t_1$ » et le « soi à $t_2$ » comme deux objets mathématiques comparables afin d'isoler les coutures axiomatiques, les tensions latentes et les transferts structurels entre domaines.

### 1.2 Les Cinq Invariants Architecturaux
1.  **Zéro VRAM (`0 Mo VRAM`) :** le compilateur fonctionne exclusivement sur CPU. Il n'effectue aucun appel LLM durant ses 6 étages de traitement. Toute l'intelligence repose sur la géométrie des embeddings `bge-m3` déjà stockés dans LanceDB, des agrégations statistiques et des métadonnées SQLite.
2.  **Budget Cognitif Strict ($K \le 3$) :** l'esprit humain ne peut pas arbitrer simultanément dix axes de tension. À tout niveau de profondeur de l'arbre, le compilateur n'expose jamais plus de $K \le 3$ axes actifs.
3.  **Compression Récursive sans Lissage :** les axes ne sont pas plats. Ils épousent l'arbre fractal et transportent systématiquement un couple $(\mu, \sigma^2)$ (polarité agrégée, variance interne) pour qu'une tension forte dans un sous-dossier ne soit jamais masquée par une moyenne neutre.
4.  **Parallaxe Multi-Échelle & Isomorphisme :** le différentiel est calculé à la fois à chaud (tour-à-tour / session), à froid (longitudinal $t_1 \rightarrow t_2$), puis projeté sur les autres branches de l'arbre pour détecter les basculements implicites.
5.  **Isolation Monorepo :** le moteur de l'Étape 2 vit dans un périmètre isolé (`apps/exocortex/`) consommant les données de `cerveau-deux` via des contrats stricts, sans polluer la boucle d'ingestion existante.

---

## 2. Architecture en Couches du Système

Le système s'articule autour de trois couches découplées : **Ingestion & Taxonomie**, **Mémoire Hybride & Persistance Temporelle**, et **Compilateur Cognitif (Pipeline 6 Étages)**.

### 2.1 Couche 1 : Socle d'Ingestion & Taxonomie Fractale (Hérité v0.9.6)
Le compilateur ne réinvente pas l'indexation. Il s'appuie directement sur les artefacts produits par la v0.9.6 :
*   **Arbre taxonomique fractal (`src/config.py`, `taxonomy_consolidator.py`) :** structure stricte à 3 niveaux :
    $$\text{Niveau 1 : } \texttt{macro\_topic} \longrightarrow \text{Niveau 2 : } \texttt{sub\_topic} \longrightarrow \text{Niveau 3 : } \texttt{entities}$$
*   **Base de croyances (`beliefs`) :** assertions atomiques extraites des échanges, horodatées, vectorisées en `bge-m3` ($d = 1024$) et rattachées à une branche de la taxonomie.
*   **Hygiène topologique (`graph_defragmenter.py`) :** passe périodique de fusion des doublons et de nettoyage des nœuds orphelins, garantissant que les centroïdes calculés en Couche 2 ne soient pas bruités par la fragmentation du graphe.

---

### 2.2 Couche 2 : Mémoire Hybride & Persistance Temporelle (SQLite + LanceDB)

La Couche 2 associe **LanceDB** (stockage vectoriel haute performance sur disque pour les embeddings `bge-m3` et les calculs cosinus par lot) et **SQLite** (registre relationnel, graphe de croyances, journaux de coutures et historique d'actualisation).

#### 2.2.1 Ajout clé : Les Snapshots de l'Arbre d'Actualisation (`tree_snapshots`)
Pour rendre l'altérité intra-individuelle calculable instantanément sur CPU sans ré-agréger tout l'historique à chaque requête, une nouvelle table **`tree_snapshots`** est introduite dans SQLite.

*   **Rôle :** figer le « toi à $t_1$ » sous la forme d'un objet mathématique léger (quelques dizaines de vecteurs centroïdes + métriques scalaires), directement comparable au « toi à $t_2$ ».
*   **Cadence de capture :**
    *   **Automatique périodique :** une fois par semaine (ex. dimanche nuit, juste après l'exécution de `graph_defragmenter.py`).
    *   **Événementielle :** à chaque consolidation taxonomique majeure (`taxonomy_consolidator.py`) ou déclenchement manuel depuis le Command Center.

#### 2.2.2 Schéma SQLite de l'Étape 2

```sql
-- 1. En-tête des snapshots temporels
CREATE TABLE IF NOT EXISTS snapshot_runs (
    snapshot_id     TEXT PRIMARY KEY,          -- ex: "snap_2026_W48"
    created_at      TIMESTAMP NOT NULL,
    trigger_type    TEXT NOT NULL,             -- 'weekly' | 'consolidation' | 'manual'
    total_beliefs   INTEGER NOT NULL,
    notes           TEXT
);

-- 2. État de l'arbre d'actualisation à l'instant t (table tree_snapshots)
CREATE TABLE IF NOT EXISTS tree_snapshots (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    snapshot_id     TEXT NOT NULL REFERENCES snapshot_runs(snapshot_id),
    node_level      INTEGER NOT NULL,          -- 1 = macro_topic, 2 = sub_topic
    node_path       TEXT NOT NULL,             -- ex: "Architecture/Exocortex"
    centroid_bge_m3 BLOB NOT NULL,             -- vecteur float32 compressé (1024 dims)
    polarity_map    JSON NOT NULL,             -- {"axis_id": {"mu": 0.42, "var": 0.18}, ...}
    belief_count    INTEGER NOT NULL,
    cohesion_score  REAL NOT NULL,             -- cosinus moyen des croyances vs centroïde
    UNIQUE(snapshot_id, node_path)
);

-- 3. Définition hiérarchique des axes bipolaires
CREATE TABLE IF NOT EXISTS cognitive_axes (
    axis_id         TEXT PRIMARY KEY,
    parent_axis_id  TEXT REFERENCES cognitive_axes(axis_id), -- NULL si méta-axe (Niveau 1)
    label_pole_neg  TEXT NOT NULL,             -- Pôle -1 (ex: "Contrôle / Déterminisme")
    label_pole_pos  TEXT NOT NULL,             -- Pôle +1 (ex: "Émergence / Exploration")
    anchor_neg_vec  BLOB NOT NULL,             -- Vecteur bge-m3 du pôle -1
    anchor_pos_vec  BLOB NOT NULL,             -- Vecteur bge-m3 du pôle +1
    linked_node     TEXT,                      -- Optionnel : ancrage sur un macro_topic/sub_topic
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
    evidence_ids    JSON NOT NULL,             -- IDs des beliefs / messages déclencheurs
    status          TEXT DEFAULT 'open'        -- 'open' | 'acknowledged' | 'resolved'
);
```

---

### 2.3 Couche 3 : Le Compilateur Cognitif (Pipeline en 6 Étages — Pur CPU)

Le compilateur prend en entrée un **État Courant $S(T)$** (le message ou contexte actif vectorisé en `bge-m3`, son rattachement taxonomique, et l'état $S(T-1)$ de la session) ainsi que la Couche 2. Il exécute séquentiellement **6 étages déterministes** en moins de $50\text{ ms}$ sur CPU.

```
[Entrée S(T)] 
   │
   ▼
[Étage 1] Projection Bipolaire Hiérarchique & Compression Récursive (μ, σ²)
   │
   ▼
[Étage 2] Pondération Contextuelle, Saillance & Ancrage Temporel
   │
   ▼
[Étage 3] Arbitrage sous Budget Strict (K <= 3) & Dépliage Conditionnel
   │
   ▼
[Étage 4] Détection des Coutures & Dissonances à Chaud (|Δθ|)
   │
   ▼
[Étage 5] Compilation du Payload Cognitif (Contrat JSON / Markdown)
   │
   ▼
[Étage 6] Moteur Différentiel : Micro-Parallaxe, Macro-Delta (t1→t2) & Isomorphisme
```

#### Étage 1 : Projection Bipolaire Hiérarchique & Compression Récursive d'Axes
Au lieu de projeter les croyances sur une liste plate d'axes, le compilateur projette les vecteurs sur une hiérarchie de **méta-axes composites** calée sur l'arbre fractal.

*   **Projection élémentaire :** pour un axe $a$ défini par ses deux pôles vectoriels $(\vec{p}_a^-, \vec{p}_a^+)$, son vecteur directeur unitaire est :
    $$\vec{u}_a = \frac{\vec{p}_a^+ - \vec{p}_a^-}{\|\vec{p}_a^+ - \vec{p}_a^-\|_2}$$
    La projection d'une croyance ou d'un énoncé $\vec{v}$ sur l'axe $a$ vaut :
    $$s_a(\vec{v}) = \vec{v} \cdot \vec{u}_a \in [-1, 1]$$
*   **Compression récursive (Méta-axes composites) :** un méta-axe de niveau 1 (pilier ou méta-principe $Z$) encapsule ses sous-axes enfants $\{Y, A, \dots\}$. Sa représentation n'est **jamais** une simple moyenne lissée, mais un couple :
    $$\Phi(Z) = \big(\mu_Z,\; \sigma_Z^2\big)$$
    où $\mu_Z$ est la polarité agrégée pondérée des sous-axes, et $\sigma_Z^2$ est la **variance interne** entre les sous-axes (ou entre les croyances du dossier).
*   **Rôle sémiotique de la variance :** $\sigma_Z^2$ agit comme une « couleur d'alerte ». Un méta-axe affichant $\mu_Z \approx 0$ avec $\sigma_Z^2 \approx 0$ indique une neutralité réelle ; un méta-axe affichant $\mu_Z \approx 0$ avec $\sigma_Z^2$ élevé signale une **tension interne cachée** (deux sous-principes qui tirent en sens inverse).

#### Étage 2 : Pondération Contextuelle, Saillance & Ancrage Temporel
Toutes les croyances d'une branche n'ont pas le même poids à l'instant $T$. Chaque croyance $b_i$ reçoit un poids dynamique $w_i(T)$ combinant trois facteurs :
$$w_i(T) = \alpha \cdot \cos(\vec{v}_{b_i}, \vec{v}_{S(T)}) + \beta \cdot e^{-\lambda (T - t_i)} + \gamma \cdot \text{freq}(b_i)$$
*   $\cos(\vec{v}_{b_i}, \vec{v}_{S(T)})$ : pertinence sémantique immédiate avec la discussion courante.
*   $e^{-\lambda (T - t_i)}$ : décroissance temporelle douce (les axiomes fondateurs conservent un plancher de poids via leur fréquence de réactivation $\text{freq}(b_i)$).
*   Les croyances dont le poids tombe sous le bruit de fond sont écartées pour garder le signal propre.

#### Étage 3 : Routage, Budget Cognitif Strict ($K \le 3$) & Dépliage Conditionnel
C'est le mécanisme de gouvernance de la complexité :
1.  **Budget strict :** au niveau racine (méta-axes), le compilateur sélectionne au maximum **$K = 3$ axes actifs**, classés par score de tension combinant saillance contextuelle, variance interne $\sigma_Z^2$ et marge de couture $|\Delta\theta_Z|$.
2.  **Dépliage conditionnel :** un méta-axe $Z$ reste **replié** (représenté uniquement par $(\mu_Z, \sigma_Z^2)$) tant que son état est stable. Il n'est **déplié** vers ses sous-axes enfants $(Y, A)$ que si l'une des deux conditions critiques est franchie :
    $$\sigma_Z^2 > \tau_\sigma \quad \text{OU} \quad |\Delta\theta_Z| > \tau_\theta$$
3.  **Conservation du budget :** lorsqu'un méta-axe $Z$ se déplie, la vue locale sur ses enfants respecte récursivement la même contrainte $K \le 3$. La charge cognitive reste donc constante quelle que soit la taille de la base de connaissances.

#### Étage 4 : Détection des Coutures & Dissonances à Chaud
L'Étage 4 compare la position du contexte courant $S(T)$ avec le socle de croyances pondérées de l'Étage 2 sur les $K \le 3$ axes actifs :
*   **Marge de couture ($|\Delta\theta|$) :** écart angulaire ou différentiel de polarité entre l'énoncé courant et la position historique consolidée :
    $$|\Delta\theta_a| = \big|s_a(\vec{v}_{S(T)}) - \mu_a^{\text{hist}}\big|$$
*   **Qualification de la friction :**
    *   *Tension dialectique :* $\sigma_a^2 > \tau_\sigma$ sans rupture frontale (deux objectifs légitimes en arbitrage).
    *   *Dissonance à chaud :* $|\Delta\theta_a| > \tau_\theta$ face à une croyance historique à fort ancrage ($\text{freq}(b_i)$ élevé).
    *   *Angle mort :* axe historiquement fort sur ce `macro_topic`, totalement absent du raisonnement courant $S(T)$.

#### Étage 5 : Compilation du Payload Cognitif
L'Étage 5 assemble le résultat des étages 1 à 4 dans un artefact unique, léger et déterministe (`CompiledCognitiveFrame`), sans aucun appel LLM. Ce payload contient :
*   Les $K \le 3$ axes actifs (avec état replié/déplié, $\mu$, $\sigma^2$, et $|\Delta\theta|$).
*   Les IDs exacts des `beliefs` en friction (pour traçabilité et citation).
*   Le résumé structuré prêt à être injecté dans `socratic_engine.py`, `drive_compiler.py` ou l'API FastAPI.

#### Étage 6 : Moteur Différentiel (Micro-Parallaxe, Macro-Delta & Isomorphisme)
L'Étage 6 remplace l'ancienne parallaxe courte par un véritable **Moteur Différentiel à trois sorties** :

1.  **Micro-parallaxe ($\Delta P_{\text{session}}$) — Court terme ($S(T)$ vs $S(T-1)$) :**
    *   Mesure le déplacement entre deux tours de parole ou deux sessions consécutives.
    *   Détecte les pivots immédiats, les glissements de vocabulaire et les angles morts ouverts en cours de réflexion.
2.  **Macro-parallaxe / Delta d'actualisation ($\Delta P_{t_1 \to t_2}$) — Longitudinal :**
    *   Compare l'état actuel d'une branche (`macro_topic` ou `sub_topic`) à un `tree_snapshot` antérieur sélectionné par fenêtre glissante (ex. $J-30$, $J-90$) ou par déclenchement thématique.
    *   Isole le **vecteur de transformation** sur la branche $B$ :
        $$\vec{\Delta}_B = \vec{c}_B(t_2) - \vec{c}_B(t_1)$$
        où $\vec{c}_B(t)$ est le centroïde `bge-m3` de la branche $B$ à l'instant $t$, accompagné du delta scalaire de polarité $\Delta\mu_a = \mu_a(t_2) - \mu_a(t_1)$.
    *   Permet de nommer précisément *comment* l'arbre s'est déformé entre deux époques.
3.  **Transfert par Isomorphisme — Transversal :**
    *   Prend le vecteur de transformation normalisé $\hat{\Delta}_B = \frac{\vec{\Delta}_B}{\|\vec{\Delta}_B\|_2}$ d'une branche $B$ ayant subi un basculement avéré, et le projette en **similarité cosinus pur CPU sur LanceDB** contre les vecteurs de dérive récents (ou les croyances naissantes) de **toutes les autres branches $B' \neq B$** de l'arbre :
        $$\text{Iso}(B \rightarrow B') = \cos(\hat{\Delta}_B,\; \vec{\Delta}_{B'}^{\text{récent}})$$
    *   **Objectif :** repérer automatiquement dans quels autres projets, dossiers ou thèmes la *même* couture ou le *même* basculement d'axiome est en train d'émerger de manière encore implicite, avant même que l'utilisateur ne l'ait verbalisé.

---

## 3. Architecture Monorepo & Intégration `cerveau-deux` (v0.9.6)

### 3.1 Cartographie `apps/exocortex/`
Le moteur de l'Étape 2 est strictement isolé dans le monorepo tout en consommant en lecture (et écriture dédiée sur ses propres tables) le socle `cerveau-deux`.

```text
monorepo/
├── apps/
│   ├── cerveau-deux/                     # Socle v0.9.6 existant
│   │   ├── src/
│   │   │   ├── config.py                 # Source de vérité de la taxonomie fractale
│   │   │   ├── taxonomy_consolidator.py  # Déclencheur de snapshot post-consolidation
│   │   │   ├── graph_defragmenter.py     # Hygiène du graphe pré-snapshot
│   │   │   ├── socratic_engine.py        # Consommateur du Compilateur (v2)
│   │   │   └── drive_compiler.py         # Générateur dynamique de Profil_Cognitif.md
│   │   └── web_gui/                      # Command Center FastAPI (UI principale)
│   │       ├── routes/
│   │       │   └── compiler_api.py       # Endpoints /api/v2/compiler/*
│   │       └── frontend/                 # Vues Coutures, Variances & Delta Temporel
│   │
│   └── exocortex/                        # NOUVEAU — Cœur isolé de l'Étape 2 (Pur CPU)
│       ├── compiler/
│       │   ├── stage1_projection.py      # Projection bipolaire & compression (μ, σ²)
│       │   ├── stage2_weighting.py       # Pondération contextuelle & décroissance
│       │   ├── stage3_budget.py          # Arbitrage K <= 3 & dépliage conditionnel
│       │   ├── stage4_seams.py           # Détection des coutures & dissonances à chaud
│       │   ├── stage5_payload.py         # Sérialisation CompiledCognitiveFrame
│       │   └── stage6_differential.py    # Micro-parallaxe, Macro-delta & Isomorphisme
│       ├── storage/
│       │   ├── snapshot_manager.py       # Création & requêtage de tree_snapshots
│       │   └── lancedb_adapter.py        # Projections cosinus vectorisées pur CPU
│       ├── schemas/
│       │   └── contracts.py              # Pydantic / Dataclasses partagés
│       └── tests/                        # Tests unitaires & benchmarks latence CPU
└── tech_specs/
    └── etape2_compilateur_cognitif.md    # Ce document
```

### 3.2 Branchement sur les Briques Existantes de la v0.9.6

#### A. Remplacement définitif de `ui_streamlit/` par `web_gui/` (Command Center FastAPI)
L'ancienne interface Streamlit est dépréciée au profit du **Command Center FastAPI (`web_gui/`)**. Trois nouvelles vues dédiées à l'Étape 2 y sont exposées via `compiler_api.py` :
*   **Radar des Méta-Axes ($K \le 3$) :** affiche les 3 axes actifs avec leur polarité $\mu$ et un code couleur piloté par la variance $\sigma^2$, permettant de cliquer pour inspecter un dépliage conditionnel.
*   **Timeline d'Actualisation ($\Delta P_{t_1 \to t_2}$) :** sélecteur de deux `tree_snapshots` affichant les branches ayant subi la plus forte déformation vectorielle $\|\vec{\Delta}_B\|$.
*   **Ponts d'Isomorphisme :** liste les alertes de transfert (« Le basculement observé dans *Branche A* commence à apparaître dans *Branche B* »).

#### B. Refonte de `socratic_engine.py` (`challenge_idea` v2)
Dans la v0.9.6, `challenge_idea` reposait sur un RAG classique cherchant des messages vieux de 6 mois sur un thème similaire. Avec l'Étape 2, `socratic_engine.py` consomme directement le `CompiledCognitiveFrame` (Étage 5) et les sorties de l'Étage 6 :
*   Au lieu de citer un vieux message au hasard, l'avocat du diable reçoit **la couture exacte** : l'axe en tension, la valeur de $|\Delta\theta|$, la croyance historique à $t_1$ (`belief_id`), la position à $t_2$, et les éventuels transferts isomorphes.
*   Le LLM (invoqué uniquement *en aval* pour la formulation dialectique, jamais pendant la compilation) pose une question chirurgicale pointant la déformation réelle de l'arbre.

#### C. Dynamisation de `Profil_Cognitif.md` via `drive_compiler.py`
Pour casser l'hystérésis du profil statique exporté sur Google Drive, une passe finale est ajoutée dans `drive_compiler.py`. Elle annexe automatiquement à la fin de `Profil_Cognitif.md` un bloc synthétique court généré depuis le dernier delta :

```markdown
## [Dérives & Coutures Actives (Top-3)]
*Généré automatiquement — Snapshot courant vs J-30 (0 Mo VRAM)*
1. **[Méta-Axe Z — Déplié sur Sous-Axe Y]** : Tension interne élevée ($\sigma^2 = 0.31$). Glissement de $+0.28$ vers le pôle [X] sur la branche `Architecture/Exocortex`.
2. **[Macro-Delta $t_1 \to t_2$]** : Déformation majeure sur `Stratégie/Produit` ($\|\vec{\Delta}\| = 0.44$). Ancien axiome `#b_104` en contradiction avec la pratique récente.
3. **[Isomorphisme détecté]** : Le basculement observé dans `Architecture/Exocortex` résonne ($\cos = 0.78$) dans les notes récentes de `Organisation/Workflow`.
```

---

## 4. Feuille de Route de Migration (Jalons M1 $\rightarrow$ M4)

### Jalon M1 : Fondations, Isolation & Persistance Temporelle
*   **Livrables :**
    *   Création du package isolé `apps/exocortex/` et des contrats de données (`contracts.py`).
    *   Migration SQLite : ajout des tables `snapshot_runs`, `tree_snapshots`, `cognitive_axes` et `seams_log`.
    *   Implémentation de `snapshot_manager.py` et branchement du hook post-exécution dans `graph_defragmenter.py` et `taxonomy_consolidator.py`.
*   **Critère de validation :** génération d'un snapshot complet de la base `cerveau-deux` en $< 2\text{ s}$ sur CPU, poids stockage $< 500\text{ Ko}$ par snapshot.

### Jalon M2 : Compilateur Cognitif 6 Étages (Pur CPU)
*   **Livrables :**
    *   Implémentation des Étages 1 à 5 (`stage1_projection.py` à `stage5_payload.py`) avec compression récursive $(\mu, \sigma^2)$ et dépliage conditionnel sous budget $K \le 3$.
    *   Implémentation de l'Étage 6 (`stage6_differential.py`) : Micro-parallaxe, Macro-delta ($\vec{\Delta}_B$) et projection par Isomorphisme sur LanceDB.
*   **Critère de validation :**
    *   `0 Mo VRAM` vérifié par profiling mémoire.
    *   Latence bout-en-bout des 6 étages $< 50\text{ ms}$ sur CPU standard pour une requête interactive.
    *   Respect strict de l'invariant $K \le 3$ sur 100 % des jeux de tests unitaires.

### Jalon M3 : Intégration Applicative v0.9.6 (`web_gui`, Socrate, Drive)
*   **Livrables :**
    *   Suppression / archivage définitif des références `ui_streamlit/`.
    *   Développement des endpoints `web_gui/routes/compiler_api.py` et des 3 vues dédiées dans le Command Center FastAPI.
    *   Branchement de `socratic_engine.py` (`challenge_idea` v2) sur le `CompiledCognitiveFrame` et les sorties de l'Étage 6.
    *   Ajout de la passe `[Dérives & Coutures Actives (Top-3)]` dans `drive_compiler.py`.
*   **Critère de validation :** un appel `challenge_idea` cite avec exactitude une couture issue du delta $t_1 \rightarrow t_2$ ; `Profil_Cognitif.md` se met à jour automatiquement sans écraser les sections manuelles.

### Jalon M4 : Calibration, Benchmarks & Mise en Production
*   **Livrables :**
    *   Calibration empirique des seuils critiques ($\tau_\sigma$, $\tau_\theta$, seuil cosinus d'isomorphisme) sur l'historique réel de `cerveau-deux`.
    *   Suite de tests de non-régression sur les snapshots historiques (rejeu de $t_1 \rightarrow t_2$).
*   **Critère de validation :** taux de faux positifs sur les alertes d'isomorphisme $< 15\text{ \%}$, stabilité validée sur 4 cycles hebdomadaires de snapshots.

---

## 5. Annexes Techniques : Contrats & Hyperparamètres

### 5.1 Contrat de Sortie de l'Étage 5 (`CompiledCognitiveFrame`)

```json
{
  "frame_id": "frm_20261130_041500",
  "timestamp": "2026-11-30T04:15:00Z",
  "active_branch": "Architecture/Exocortex",
  "budget_k": 3,
  "active_axes": [
    {
      "axis_id": "meta_determinisme_emergence",
      "level": 1,
      "mu": 0.12,
      "variance": 0.34,
      "delta_theta": 0.41,
      "unfolded": true,
      "children": [
        {
          "axis_id": "sub_cpu_vs_llm",
          "mu": -0.78,
          "variance": 0.05,
          "delta_theta": 0.10
        },
        {
          "axis_id": "sub_regles_vs_heuristiques",
          "mu": 0.62,
          "variance": 0.11,
          "delta_theta": 0.48
        }
      ]
    }
  ],
  "differential": {
    "micro_parallax": {
      "shift_magnitude": 0.22,
      "pivot_detected": false
    },
    "macro_delta": {
      "reference_snapshot": "snap_2026_W44",
      "branch_drift_norm": 0.39,
      "primary_shifted_axis": "sub_regles_vs_heuristiques"
    },
    "isomorphisms": [
      {
        "target_branch": "Organisation/Workflow",
        "cosine_similarity": 0.78,
        "confidence": "high"
      }
    ]
  },
  "evidence_belief_ids": ["b_0412", "b_0891", "b_1024"]
}
```

### 5.2 Hyperparamètres & Seuils par Défaut (Calibration Initiale)

| Paramètre | Symbole | Valeur par défaut | Rôle |
| :--- | :---: | :---: | :--- |
| Budget cognitif maximal | $K$ | $3$ | Nombre maximal d'axes exposés par niveau |
| Seuil de dépliage (variance) | $\tau_\sigma$ | $0.25$ | Déplie un méta-axe si la tension interne dépasse ce seuil |
| Seuil de couture / dissonance | $\tau_\theta$ | $0.35$ | Déclenche une alerte de dissonance à chaud ou un dépliage |
| Seuil d'isomorphisme | $\tau_{\text{iso}}$ | $0.72$ | Similarité cosinus minimale pour signaler un transfert transversal |
| Facteur de décroissance temporelle | $\lambda$ | $0.015\text{ j}^{-1}$ | Demi-vie d'environ 46 jours hors réactivation |
| Poids sémantique / temps / fréquence | $(\alpha, \beta, \gamma)$ | $(0.55, 0.25, 0.20)$ | Pondération des `beliefs` à l'Étage 2 |