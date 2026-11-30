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
