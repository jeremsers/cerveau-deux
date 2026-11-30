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
