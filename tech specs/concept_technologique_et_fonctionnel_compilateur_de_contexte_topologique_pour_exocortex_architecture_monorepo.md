# Concept Technologique et Fonctionnel — Compilateur de Contexte Topologique pour Exocortex & Architecture Monorepo

## 1. Thèse Centrale : Dépasser le RAG Plat

Les systèmes de mémoire personnelle assistés par LLM s'appuient généralement sur un RAG vectoriel classique : découpage naïf de notes en blocs, recherche des $N$ plus proches voisins par similarité cosinus, puis concaténation brute dans la fenêtre de contexte. Cette approche échoue sur quatre plans structurels :

1. **Anisotropie du cosinus et cécité pragmatique :** Deux textes partageant le même vocabulaire mais défendant des positions opposées (une hypothèse validée et sa réfutation, un principe et sa violation) obtiennent des scores cosinus positifs très proches. Le retrieval confond *thème partagé* et *polarité d'accord*.
2. **Pourrissement de contexte (*context rot*) :** Injecter des dizaines de fragments bruts de pertinence inégale dilue l'attention du modèle local et augmente les hallucinations de synthèse.
3. **Amnésie de trajectoire :** Un RAG statique ne sait pas distinguer une note consultée vingt fois (saturée) d'un angle mort jamais mobilisé, ni détecter qu'un raisonnement vient de pivoter entre deux sessions.
4. **Budget cognitif fixe :** Qu'une requête soit triviale ou fortement conflictuelle, le pipeline mobilise le même nombre de documents et le même budget d'inférence.

Le **Compilateur de Contexte Topologique** répond à ces quatre failles en remplaçant la recherche documentaire plate par une **étape de compilation déterministe sur CPU (`0 Mo VRAM`)**. Avant que le LLM (`gemma-4` via `llama-server`) ne produise le moindre token, le compilateur projette la requête et l'état courant dans un espace topologique structuré, calcule les tensions actives, mesure la parallaxe par rapport aux sessions précédentes, ajuste dynamiquement le budget cognitif, et émet un **paquet de contexte compilé** court, structuré et sans ambiguïté.

---

## 2. Architecture Fonctionnelle de l'Exocortex

L'Exocortex (`cerveau-deux`) s'organise en quatre couches strictement séparées.

### 2.1 Couche 1 — Ingestion Asynchrone & Télémétrie Cognitive
* **Sources hétérogènes :** Surveillance événementielle (`watchdog`) du coffre Obsidian, capture de télémétrie d'activité locale, et ingestion incrémentale de journaux externes (historiques de projets, discussions, ressources consultées).
* **Distillation multi-passes :** Transformation asynchrone des sessions brutes en notes Markdown Obsidian atomiques, typées et reliées (entités, décisions, questions ouvertes, états Kanban de projets).
* **Contrainte de sobriété :** Aucune ré-indexation globale bloquante ; chaque delta de fichier ou de session passe par une file d'attente locale.

### 2.2 Couche 2 — Mémoire Hybride (Géométrie + Graphe + Vérité Humaine)
L'état persistant repose sur trois stockages complémentaires, chacun cantonné à ce qu'il fait le mieux :

| Stockage | Rôle strict | Contenu |
| :--- | :--- | :--- |
| **Obsidian (Markdown)** | Source de vérité lisible et pérenne | Notes distillées, fiches concepts, synthèses de sessions, décisions de design |
| **LanceDB (`bge-m3` ONNX CPU)** | Géométrie sémantique dense | Embeddings des notes, ancres bipolaires, sous-espaces conceptuels |
| **SQLite** | Topologie relationnelle & télémétrie | Graphe d'adjacence léger (arêtes typées : *contredit*, *dépend_de*, *prolonge*, *bloque*), métriques d'activité, historique de satiété et de parallaxe |

Le *Graph RAG* léger s'exécute entièrement en local : LanceDB identifie les points d'entrée sémantiques, puis SQLite étend le voisinage à 1 ou 2 sauts sur les arêtes causales et décisionnelles afin de ramener les contre-arguments ou prérequis invisibles au seul cosinus.

### 2.3 Couche 3 — Le Compilateur de Contexte Topologique (Pipeline 7 Étages)
Le cœur algorithmique transpose directement les mécaniques éprouvées du noyau cognitif CPU :

1. **Étage 1 — Projection Signée Bipolaire (`bge-m3` CPU) :**
   Chaque axe de lecture (domaine de projet, principe d'arbitrage, axe philosophique ou contrainte technique) est défini par une paire d'ancres $(e_k^+, e_k^-)$ et un `short_label` propre de 3 à 5 mots. La projection brute annule le fond lexical commun :
   $$s_k^{\text{brut}} = \text{clip}\Big(\kappa \cdot \big(\cos(x, e_k^+) - \cos(x, e_k^-)\big),\ -1,\ +1\Big)$$
   Un texte qui attaque une hypothèse sort négatif même s'il emploie exactement le même vocabulaire que la note d'origine.

2. **Étage 2 — Résolution Située & Allocation de Budget ($I_{\text{eff}}$) :**
   À partir de la résonance sur le **Top-3** pondéré des axes (limite de Halford) et de la charge cognitive courante (nombre de projets concurrents, ambiguïté de la requête, fatigue/dispersion détectée par télémétrie), le compilateur calcule une résolution effective $I_{\text{eff}} \in [0, 1]$ qui choisit le régime $K \in \{1, 2, 3\}$ :
   * **$K = 1$ (Direct / Basse friction) :** Retrieval minimal (`rag_top_k` réduit), réflexion coupée (`thinking_budget = 0`), réponse concise.
   * **$K = 2$ (Croisé / Analytique) :** Mise en tension de 2 axes ou 2 clusters de notes, budget de réflexion modéré.
   * **$K = 3$ (Synthèse / Arbitrage profond) :** Mobilisation du graphe d'adjacence étendu, détection de dissonances inter-projets, budget de réflexion élevé.

3. **Étage 3 — Sous-Espace Actif $S(T)$ & Mécanique de Satiété :**
   Sélection des $K$ axes ou nœuds dominants pondérés par la mémoire de travail ($\lambda$) et modulés par la **satiété** (`satiety_impulse`, `satiety_decay`). Si un même axe ou une même note monopolise plusieurs tours consécutifs, sa satiété fait naturellement émerger les angles adjacents non encore explorés.

4. **Étage 4 — Intégrale Duale & Dissonance à Chaud :**
   Le compilateur confronte la tendance de fond de la base de connaissances ($J_{\text{global}}$, filtrée par un masque de domaine) à la lecture focalisée du tour courant ($J_{\text{active}}$) :
   $$J_{\text{total}} = (1 - \lambda_{\text{eff}}) \cdot J_{\text{global}} + \lambda_{\text{eff}} \cdot J_{\text{active}}$$
   Un écart de signe franc entre le fond historique et l'intuition immédiate lève un drapeau de **dissonance à chaud** (*hot dissonance*), signalant au LLM (et à l'utilisateur) une contradiction à expliciter plutôt qu'à lisser.

5. **Étage 5 — Porte de Décision & Zones de Couture :**
   Comparaison de $J_{\text{total}}$ au seuil effectif $\theta_{\text{eff}}$ (incluant le coût d'enjeu de la décision). La marge $\Delta\theta = J_{\text{total}} - \theta_{\text{eff}}$ identifie les **zones de couture** ($|\Delta\theta|$ faible) où le système doit exposer l'incertitude et les conditions de bascule au lieu de trancher artificiellement.

6. **Étage 6 — Parallaxe Cognitive ($\Delta P$) :**
   Mesure du déplacement du sous-espace actif $S(T)$ par rapport au tour ou à la session précédente $S(T-1)$ sur un même objet ou projet. Le compilateur détecte ainsi les rotations d'angle, les revirements de polarité et les **angles morts** (axes situés sous le seuil représentationnel `projection_threshold`).

7. **Étage 7 — Projecteur de Transmission (`ContextTransmissionProjector`) :**
   Traduit l'état topologique en un bloc d'en-tête compact, syntaxiquement propre et non ambigu (labels courts sans guillemets littéraux, aucune troncature au milieu d'une phrase, séparation stricte entre posture analytique, nœuds de mémoire sélectionnés et tensions actives). Les sorties structurées critiques (mises à jour Kanban, audit de cohérence, classification de notes) sont verrouillées par grammaires **GBNF**.

### 2.4 Couche 4 — Exécution Locale & Interfaces Humaines
* **Runtime génératif unifié :** `llama-server` (`gemma-4` GGUF sur RTX 4070 Ti Super 16 Go VRAM), avec budget de réflexion **additif** (`max_tokens_total = reply_max_tokens + thinking_budget`) et séparation stricte entre `thinking_text` (journalisé) et `reply_text` (affiché).
* **Tableau de bord Streamlit :** Suivi de télémétrie cognitive, vue Kanban des projets actifs, exploration des tensions/dissonances détectées.
* **Export de *Handoff* unifié :** Capacité à compiler un instantané compact (`<= 150 Ko`) d'un projet ou d'une campagne d'audit pour le transmettre à un sparring partner externe sans manutention de fichiers.

---

## 3. Architecture du Futur Monorepo Unifié

### 3.1 Justification Technique : Pourquoi un Monorepo ?
Deux systèmes majeurs convergent vers exactement la même infrastructure :
1. **L'Exocortex (`cerveau-deux`) :** Compilation de contexte topologique, mémoire hybride, distillation, télémétrie cognitive.
2. **Le Moteur JDR / Simulation d'Agents (`civilizational-seed`) :** Psychologie d'agents sur grille latente à 7 axes, parallaxe interpersonnelle, dynamique multi-générationnelle (`CIV-01`), hydratation paresseuse (`LAZY-01`), adaptateurs VN.

Maintenir deux dépôts séparés provoque une divergence inévitable : chaque correction fondamentale (projection bipolaire `bge-m3`, enforcement de `reasoning_budget` sur `llama-server`, parsing `<|channel>thought`, normalisation du projecteur de transmission, compilateur `LATEST_HANDOFF.md`) devrait être répliquée et testée deux fois. Le monorepo impose **une seule vérité algorithmique** partagée par toutes les verticales.

### 3.2 Arborescence Cible du Monorepo

```text
monorepo/
├── pyproject.toml                  # Workspace Python unifié (uv / pytest / ruff)
├── RUN_WORKSPACE.bat               # Lanceur One-Click unifié (tests, audits, apps, handoff)
├── scripts/
│   ├── run_v2.ps1                  # Orchestrateur PowerShell (pytest, audits, handoff, serveurs)
│   └── check_boundaries.py         # Vérification automatique des règles d'import packages/apps
├── docs/
│   ├── architecture/               # ADR, invariants matériels (0 Mo VRAM CPU), contrats
│   ├── exocortex/                  # Specs fonctionnelles & roadmap Exocortex
│   └── rpg_engine/                 # Specs v2.0.0+, backlog civilizational-seed
│
├── packages/                       # BRIQUES PARTAGÉES (zéro dépendance vers apps/)
│   ├── schemas/                    # Contrats Pydantic versionnés (traces, hyperparams, handoff)
│   ├── cognitive_core/             # Noyau mathématique CPU 7 étages (0 Mo VRAM)
│   │   ├── models.py               # SimulationHyperparams, états, régimes K
│   │   ├── bipolar_projection.py   # Projection différentielle (cos_pos - cos_neg)
│   │   ├── pipeline_stages.py      # I_eff Top-3, S(T), satiété, intégrale duale, porte, parallaxe
│   │   ├── transmission.py         # Moteur générique de projection textuelle sans troncature
│   │   └── solver.py               # Résolution de profils / pondérations
│   ├── memory_topology/            # Couche stockage & graphe hybride (0 Mo VRAM)
│   │   ├── embedding_bridge.py     # Runtime bge-m3 ONNX CPU unique + mode mock déterministe
│   │   ├── lancedb_store.py        # Index vectoriel mutualisé
│   │   ├── sqlite_graph.py         # Adjacence typée, états persistants, télémétrie
│   │   └── obsidian_io.py          # Lecture/écriture Markdown & frontmatter YAML
│   ├── llm_runtime/                # Connecteurs d'inférence & structuration
│   │   ├── llama_cpp.py            # Client llama-server (budget additif, split thought/reply)
│   │   ├── gbnf.py                 # Grammaires de sortie structurée + failover
│   │   └── prompt_guards.py        # Contraintes de registre, anti-troncature, budgets
│   └── audit_harness/              # Harnais d'évaluation déterministe & zéro-manutention
│       ├── runner.py               # Exécution appariée par seeds (CRN)
│       ├── sweeps.py               # OFAT, grilles 2D, ablations
│       ├── triage.py               # Drapeaux mécaniques (UNCLOSED_THOUGHT, TRUNCATED, etc.)
│       ├── aggregator.py           # Agrégation conditionnelle & détection de coutures
│       ├── handoff.py              # Compilateur LATEST_HANDOFF.md (<= 150 Ko, duels appariés)
│       └── html_compiler.py        # Rapport hors-ligne optionnel (X-Ray / Diff)
│
├── apps/                           # VERTICALES MÉTIER (isolées entre elles)
│   ├── exocortex/                  # Ex-cerveau-deux
│   │   ├── collectors/             # Watchdog Obsidian, télémétrie d'activité, import logs
│   │   ├── distiller/              # Distillation multi-passes Gemma 4 -> Obsidian
│   │   ├── context_compiler/       # Instanciation du cognitive_core pour compilation de contexte
│   │   ├── probes/                 # Sondes d'audit Exocortex (détection de contradiction, dérive)
│   │   └── ui_streamlit/           # Dashboard télémétrie, Kanban, explorateur de tensions
│   │
│   └── rpg_engine/                 # Moteur JDR v2.0.0-civilizational-seed
│       ├── taxonomy/               # Grilles 7 axes PNJ (ancres pos/neg + short_label)
│       ├── simulation/             # Boucle tour par tour, CIV-01 (générations), LAZY-01
│       ├── adapters/               # SillyTavern, Foundry VTT, NullAdapter / VN (ComfyUI, TTS)
│       ├── probes/                 # Sondes 1 à 5 (anti_sycophancy, parallax, lying, I_eff...)
│       └── api/                    # Backend FastAPI dédié
│
├── tests/                          # Tests unitaires, contrat et non-régression par couche
│   ├── packages/                   # Tests rapides CPU (0 Mo VRAM)
│   └── apps/                       # Tests spécifiques Exocortex & RPG
│
├── models/                         # Non versionné (bge-m3-onnx, GGUF Gemma 4)
├── data/                           # Non versionné (bases isolées par app : exocortex/, rpg/)
└── audits/                         # Artefacts de campagnes + LATEST_HANDOFF.md fixe
```

### 3.3 Matrice de Mutualisation vs Spécialisation

| Composant | Partagé (`packages/`) | Spécifique `apps/exocortex` | Spécifique `apps/rpg_engine` |
| :--- | :--- | :--- | :--- |
| **Projection bipolaire `bge-m3`** | Formule, cache ONNX CPU, normalisation | Ancres sur axes conceptuels, projets et décisions | Ancres sur traits psychologiques et valeurs PNJ |
| **Résolution $I_{\text{eff}}$ & régime $K$** | Calcul Top-3, seuils, charge cognitive | Charge issue de la télémétrie et complexité de requête | Charge issue du stress de scène, de l'enjeu et du mensonge |
| **Mémoire & Satiété** | Décroissance $\lambda$, impulsion, parallaxe $\Delta P$ | Rotation d'angles entre notes et sessions de travail | Rotation d'angles d'un PNJ face à une cible sur plusieurs tours |
| **Projecteur de Transmission** | Gabarits propres sans guillemets ni troncature | Bloc `[Contexte compilé]` (tensions, angles morts, notes) | Bloc `[Posture interne]` (verdict, polarité, façade) |
| **Runtime `gemma-4`** | Connecteur `llama-server`, budget additif, split `thought`/`reply`, GBNF | Distillation multi-passes, revue critique de notes, Kanban | Génération de répliques incarnées, registre parlé direct |
| **Harnais d'Audit** | Runner CRN, OFAT, triage, `LATEST_HANDOFF.md` | Sondes de qualité de contexte et fidélité de distillation | Sondes 1–5 + duels Blind A/B + audit multi-générationnel `CIV-01` |

### 3.4 Règles d'Or et Invariants du Monorepo
1. **Graphe de dépendances strictement unidirectionnel :**
   $$\text{apps/*} \longrightarrow \text{packages/audit\_harness} \longrightarrow \text{packages/cognitive\_core} \longrightarrow \text{packages/schemas}$$
   Aucun module dans `apps/exocortex` ne peut importer quoi que ce soit depuis `apps/rpg_engine` (et inversement). Toute fonction utile aux deux doit descendre dans `packages/` avec tests unitaires dédiés.
2. **Invariant `0 Mo VRAM` sur les tests et audits CPU :** Toute la suite `tests/packages/` et les campagnes CPU doivent s'exécuter sans serveur LLM ni allocation GPU.
3. **Isolation des données :** Les bases SQLite, tables LanceDB et coffres de données restent physiquement séparés (`data/exocortex/` vs `data/rpg/`). Le code converge, jamais les données personnelles avec les mondes fictifs.
4. **Handoff unique universel :** Quel que soit le sous-projet audité, la sortie vers l'auditeur externe converge vers un seul artefact plafonné (`audits/LATEST_HANDOFF.md`, `<= 150 Ko`), incluant métriques agrégées et duels qualitatifs appariés.

---

## 4. Stratégie de Migration Incrémentale (Zéro Big-Bang)

La bascule vers le monorepo ne doit bloquer ni la validation du moteur JDR ni l'usage quotidien de l'Exocortex. Elle suit quatre jalons courts :

1. **Jalon M0 — Stabilisation du socle cognitif (`V2-J1` vert) :**
   Terminer Correction 1 (plomberie `gemma-4`, projection bipolaire `bge-m3`, `LatentTransmissionProjector`, décompression $I_{\text{eff}}$) et valider `LATEST_HANDOFF.md` dans le dépôt actuel du moteur JDR. On n'extrait pas un noyau encore en cours de déboguage.
2. **Jalon M1 — Extraction des `packages/` :**
   Créer le workspace monorepo, déplacer le noyau cognitif, le bridge `bge-m3`, le connecteur `llama-server` et le harnais d'audit dans `packages/`, et passer `apps/rpg_engine` dessus à tests constants (`0` régression). Ajouter `scripts/check_boundaries.py` dans `pytest`.
3. **Jalon M2 — Greffe de `cerveau-deux` en `apps/exocortex` :**
   Importer les collecteurs, le distillateur et l'interface Streamlit de l'Exocortex dans `apps/exocortex`. Brancher sa couche mémoire sur `packages/memory_topology` et son runtime sur `packages/llm_runtime` (gain immédiat : un seul connecteur `gemma-4` propre avec split `thought`/`reply` et un seul bridge `bge-m3`).
4. **Jalon M3 — Activation du Compilateur de Contexte Topologique sur l'Exocortex :**
   Remplacer le retrieval plat de l'Exocortex par un `ContextCompiler` instanciant `packages/cognitive_core` (ancres bipolaires sur tes axes de projets/réflexions, détection de dissonance avec tes notes existantes, parallaxe inter-sessions) et créer 3 à 5 sondes d'audit Exocortex rejouables via le même `audit_harness`.

---

## 5. Risques Principaux et Garde-Fous

| Risque | Symptôme | Garde-fou architectural |
| :--- | :--- | :--- |
| **Sur-couplage prématuré** | Modifier une mécanique de mensonge social JDR casse le compilateur de l'Exocortex | Les modules cognitifs restent activables par interrupteurs (`cognitive_modules`) et chaque app fournit son propre profil de configuration |
| **Inflation de complexité pour l'utilisateur** | Télémétrie trop dense, manutention de scripts et fichiers multiples | Un seul point d'entrée (`RUN_WORKSPACE.bat`) et un seul fichier de sortie d'audit (`LATEST_HANDOFF.md`) lu et décompressé par l'auditeur IA |
| **Dérive des ancres bipolaires** | Un axe mal formulé écrase ou inverse la projection `bge-m3` | Chaque nouvel axe ajouté dans `exocortex` ou `rpg_engine` est validé par un test unitaire de polarité croisée (`cos_pos - cos_neg` positif sur l'accord, négatif sur la contradiction) |