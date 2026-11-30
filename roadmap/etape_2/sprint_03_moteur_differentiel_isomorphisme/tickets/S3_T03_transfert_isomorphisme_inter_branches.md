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
